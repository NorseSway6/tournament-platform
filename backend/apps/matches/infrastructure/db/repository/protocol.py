from dataclasses import fields
from typing import Any

from django.db.models import Exists, Max, OuterRef
from django.utils import timezone

from apps.common.errors import (
    NotFoundError,
)
from apps.discipline.application.public import DisciplineOperations
from apps.matches.domain.entities import Match as DomainMatch
from apps.matches.domain.event import MatchEvent as DomainEvent
from apps.matches.domain.event_validation import (
    EventReference,
    EventValidationContext,
)
from apps.matches.infrastructure.db.mappers import match_to_domain, save_match_state
from apps.matches.infrastructure.db.models import Match, MatchEvent
from apps.matches.infrastructure.db.projections.read import event_view

# Срок жизни аренды матча и поля строки Match, в которых она хранится.
from apps.matches.infrastructure.db.repository.cards import (
    _voided_event_ids,
    reconcile_second_caution_dismissals,
    validate_card_event,
)
from apps.registrations.application.eligibility import PlayerEligibilityReader


def _get_match_for_update(match_id: int) -> Match:
    """Загружает строку матча под блокировкой для последовательных изменений."""
    match = Match.objects.select_for_update().filter(pk=match_id).first()
    if match is None:
        raise NotFoundError("Match not found")
    return match


def judge_match_ids(judge_id: int) -> set[int]:
    """Возвращает матчи, арендованные указанным судьёй и ещё не истёкшие."""
    return set(
        Match.objects.filter(
            lease_judge_id=judge_id,
            lease_token__isnull=False,
            lease_expires_at__gt=timezone.now(),
        ).values_list("id", flat=True)
    )


def event_validation_context(
    match: Match | DomainMatch, event_data: dict[str, Any], reader: PlayerEligibilityReader
) -> EventValidationContext:
    """Загружает факты протокола и передаёт их доменной политике."""
    participant_ids = {match.home_entry_id, match.away_entry_id} - {None}
    entry_id = event_data["entry_id"]
    player_ids = {
        event_data.get(field)
        for field in (
            "entry_player_id",
            "related_entry_player_id",
            "assistant_entry_player_id",
            "goalkeeper_entry_player_id",
        )
    } - {None}
    eligibility = reader(match.id, player_ids)
    player_entries = eligibility.entries
    eligible_players = eligibility.eligible
    linked_id = event_data.get("linked_event_id")
    shootout_number = event_data.get("shootout_number")
    active_penalty_award = penalty_has_shot = shootout_number_used = False
    if linked_id is not None or shootout_number is not None:
        voided_ids = _voided_event_ids(match.id)
        if linked_id is not None:
            active_penalty_award = (
                MatchEvent.objects.filter(
                    pk=linked_id,
                    match_id=match.id,
                    type=MatchEvent.Type.PENALTY_AWARDED,
                    entry_id=entry_id,
                )
                .exclude(pk__in=voided_ids)
                .exists()
            )
            penalty_has_shot = (
                MatchEvent.objects.filter(
                    match_id=match.id,
                    type=MatchEvent.Type.SHOT,
                    linked_event_id=linked_id,
                )
                .exclude(pk__in=voided_ids)
                .exists()
            )
        if shootout_number is not None:
            shootout_number_used = (
                MatchEvent.objects.filter(
                    match_id=match.id,
                    type=MatchEvent.Type.SHOOTOUT_KICK,
                    shootout_number=shootout_number,
                )
                .exclude(pk__in=voided_ids)
                .exists()
            )
    target_id = event_data.get("target_event_id")
    target = (
        MatchEvent.objects.filter(pk=target_id, match_id=match.id).first()
        if target_id is not None
        else None
    )
    return EventValidationContext(
        participant_ids=participant_ids,
        player_entries=player_entries,
        eligible_players=eligible_players,
        active_penalty_award=active_penalty_award,
        penalty_has_shot=penalty_has_shot,
        shootout_number_used=shootout_number_used,
        target=EventReference(target.id, target.type, target.derived_from_event_id)
        if target
        else None,
    )


def score_inputs(match_id: int) -> list[dict]:
    return list(
        MatchEvent.objects.filter(match_id=match_id).values(
            "id", "type", "entry_id", "target_event_id", "period", "shot_outcome"
        )
    )


def void_linked_penalty_shots(match: Match, penalty_event: MatchEvent) -> list[MatchEvent]:
    """Аннулирует попытку, связанную с отменённым назначением пенальти."""
    voided_ids = _voided_event_ids(match)
    linked_shots = MatchEvent.objects.filter(
        match=match,
        type=MatchEvent.Type.SHOT,
        linked_event=penalty_event,
    ).exclude(pk__in=voided_ids)
    last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
    events = []
    for shot in linked_shots:
        last_seq += 1
        event = MatchEvent.objects.create(
            match=match,
            seq=last_seq,
            type=MatchEvent.Type.VOID,
            target_event=shot,
            source=MatchEvent.Source.SYSTEM,
        )
        event.voided = False
        events.append(event)
    return events


def _event_entity(event: MatchEvent) -> DomainEvent:
    return DomainEvent(**{field.name: getattr(event, field.name) for field in fields(DomainEvent)})


def _project_events(events):
    return [event_view(event) for event in events]


class DjangoProtocolRepository:
    def __init__(
        self, eligibility_reader: PlayerEligibilityReader, discipline: DisciplineOperations
    ):
        self.eligibility_reader = eligibility_reader
        self.discipline = discipline

    def lock_match(self, match_id: int) -> DomainMatch:
        return match_to_domain(_get_match_for_update(match_id))

    def save_match(self, match: DomainMatch) -> None:
        save_match_state(Match.objects.get(pk=match.id), match)

    def validation_context(self, match, data):
        return event_validation_context(match, data, self.eligibility_reader)

    score_inputs = staticmethod(score_inputs)

    def validate_card(self, match_id, data, *, ignored_event_ids=None):
        validate_card_event(
            Match.objects.select_related("tournament").get(pk=match_id),
            data,
            ignored_event_ids=ignored_event_ids,
            discipline=self.discipline,
        )

    def cancel_penalty_shots(self, match_id, target_id):
        return _project_events(
            void_linked_penalty_shots(
                Match.objects.get(pk=match_id), MatchEvent.objects.get(pk=target_id)
            )
        )

    def reconcile_cards(self, match_id):
        return _project_events(
            reconcile_second_caution_dismissals(Match.objects.get(pk=match_id), self.discipline)
        )

    def existing_event(self, match_id, event_data):
        existing = MatchEvent.objects.filter(pk=event_data["id"]).first()
        if existing is None and event_data["client_seq"] is not None:
            existing = MatchEvent.objects.filter(
                match_id=match_id,
                device_id=event_data["device_id"],
                client_seq=event_data["client_seq"],
            ).first()
        return _event_entity(existing) if existing else None

    def create_event(self, match, event_data):
        last_seq = (
            MatchEvent.objects.filter(match_id=match.id).aggregate(value=Max("seq"))["value"] or 0
        )
        event = MatchEvent.objects.create(
            id=event_data["id"],
            match_id=match.id,
            seq=last_seq + 1,
            device_id=event_data["device_id"],
            client_seq=event_data["client_seq"],
            type=event_data["type"],
            entry_id=event_data["entry_id"],
            player_id=event_data["entry_player_id"],
            related_player_id=event_data.get("related_entry_player_id"),
            assistant_id=event_data.get("assistant_entry_player_id"),
            goalkeeper_id=event_data.get("goalkeeper_entry_player_id"),
            linked_event_id=event_data.get("linked_event_id"),
            shot_outcome=event_data.get("shot_outcome"),
            goal_kind=event_data.get("goal_kind"),
            restart_kind=event_data.get("restart_kind"),
            shootout_number=event_data.get("shootout_number"),
            card_reason=event_data["reason_code"],
            reason_note=event_data["reason_note"] or "",
            period=event_data["period"],
            clock_ms=event_data["clock_ms"],
            minute=event_data["minute"],
            second=event_data["second"],
            client_created_at=event_data["client_created_at"],
            target_event_id=event_data["target_event_id"],
            needs_review=event_data["needs_review"],
            source=MatchEvent.Source.JUDGE,
        )
        return _event_entity(event)

    def generated_events(self, event_id):
        return _project_events(
            MatchEvent.objects.filter(derived_from_event_id=event_id)
            .select_related("player__player", "assistant__player", "goalkeeper__player")
            .order_by("seq")
        )

    def event_view(self, event_id):
        voids = MatchEvent.objects.filter(type=MatchEvent.Type.VOID, target_event_id=OuterRef("pk"))
        row = (
            MatchEvent.objects.annotate(voided=Exists(voids))
            .select_related("player__player", "assistant__player", "goalkeeper__player")
            .get(pk=event_id)
        )
        return event_view(row)

    def last_seq(self, match_id):
        return (
            MatchEvent.objects.filter(match_id=match_id).aggregate(value=Max("seq"))["value"] or 0
        )

    def by_id(self, event_id):
        row = MatchEvent.objects.filter(pk=event_id).first()
        return _event_entity(row) if row else None

    def is_voided(self, match_id, event_id):
        return MatchEvent.objects.filter(
            match_id=match_id, type=MatchEvent.Type.VOID, target_event_id=event_id
        ).exists()

    def generated_dismissal_ids(self, target):
        return set(
            MatchEvent.objects.filter(
                match_id=target.match_id,
                type=MatchEvent.Type.RED,
                entry_id=target.entry_id,
                player_id=target.player_id,
                derived_from_event__isnull=False,
            ).values_list("id", flat=True)
        )

    def append_void(self, match_id, target_id):
        return MatchEvent.objects.create(
            match_id=match_id,
            seq=self.last_seq(match_id) + 1,
            type=MatchEvent.Type.VOID,
            target_event_id=target_id,
            source=MatchEvent.Source.ORGANIZER,
        ).id

    def append_replacement(self, match_id, replacement):
        row = MatchEvent.objects.create(
            match_id=match_id,
            seq=self.last_seq(match_id) + 1,
            type=replacement["type"],
            entry_id=replacement.get("entry_id"),
            player_id=replacement.get("entry_player_id"),
            related_player_id=replacement.get("related_entry_player_id"),
            assistant_id=replacement.get("assistant_entry_player_id"),
            goalkeeper_id=replacement.get("goalkeeper_entry_player_id"),
            linked_event_id=replacement.get("linked_event_id"),
            shot_outcome=replacement.get("shot_outcome"),
            goal_kind=replacement.get("goal_kind"),
            restart_kind=replacement.get("restart_kind"),
            shootout_number=replacement.get("shootout_number"),
            card_reason=replacement.get("reason_code"),
            reason_note=replacement.get("reason_note") or "",
            period=replacement.get("period"),
            clock_ms=replacement.get("clock_ms"),
            minute=replacement.get("minute"),
            second=replacement.get("second"),
            source=MatchEvent.Source.ORGANIZER,
        )
        return event_view(row)

    def organization_id(self, match_id):
        return Match.objects.values_list("tournament__organization_id", flat=True).get(pk=match_id)
