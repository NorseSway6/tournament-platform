import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.matches.domain.relations import event_relation_error


class MatchEvent(models.Model):
    class Period(models.TextChoices):
        FIRST_HALF = "first_half", "First half"
        HALF_TIME = "half_time", "Half time"
        SECOND_HALF = "second_half", "Second half"
        EXTRA_TIME_FIRST = "extra_time_first", "First extra time"
        EXTRA_TIME_SECOND = "extra_time_second", "Second extra time"
        PENALTIES = "penalties", "Penalties"

    class Source(models.TextChoices):
        JUDGE = "judge", "Judge"
        ORGANIZER = "organizer", "Organizer"
        SYSTEM = "system", "System"

    class Type(models.TextChoices):
        SHOT = "shot"
        OWN_GOAL = "own_goal"
        PENALTY_AWARDED = "penalty_awarded"
        SHOOTOUT_KICK = "shootout_kick"
        FOUL = "foul"
        OFFSIDE = "offside"
        RESTART = "restart"
        INJURY = "injury"
        YELLOW = "yellow"
        RED = "red"
        SUBSTITUTION = "sub"
        PERIOD_START = "period_start"
        PERIOD_END = "period_end"
        PAUSE = "pause"
        RESUME = "resume"
        FINISH = "finish"
        VOID = "void"
        REVIEW_OK = "review_ok"
        NOTE = "note"

    class ShotOutcome(models.TextChoices):
        GOAL = "goal", "Goal"
        SAVED = "saved", "Saved"
        BLOCKED = "blocked", "Blocked"
        OFF_TARGET = "off_target", "Off target"
        WOODWORK = "woodwork", "Woodwork"

    class GoalKind(models.TextChoices):
        OPEN_PLAY = "open_play", "Open play"
        PENALTY = "penalty", "Penalty"
        DIRECT_FREE_KICK = "direct_free_kick", "Direct free kick"
        OTHER_SET_PIECE = "other_set_piece", "Other set piece"

    class RestartKind(models.TextChoices):
        CORNER = "corner", "Corner"
        DIRECT_FREE_KICK = "direct_free_kick", "Direct free kick"
        INDIRECT_FREE_KICK = "indirect_free_kick", "Indirect free kick"
        THROW_IN = "throw_in", "Throw-in"
        GOAL_KICK = "goal_kick", "Goal kick"
        KICKOFF = "kickoff", "Kick-off"

    class ShootoutOutcome(models.TextChoices):
        SCORED = "scored", "Scored"
        SAVED = "saved", "Saved"
        MISSED = "missed", "Missed"
        WOODWORK = "woodwork", "Woodwork"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    match = models.ForeignKey("matches.Match", on_delete=models.PROTECT, related_name="events")
    seq = models.PositiveIntegerField()
    device_id = models.UUIDField(null=True, blank=True)
    client_seq = models.PositiveIntegerField(null=True, blank=True)
    type = models.CharField(max_length=20, choices=Type.choices)
    entry = models.ForeignKey(
        "registrations.TournamentEntry",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    player = models.ForeignKey(
        "registrations.EntryPlayer",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="match_events",
    )
    related_player = models.ForeignKey(
        "registrations.EntryPlayer",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="related_match_events",
    )
    assistant = models.ForeignKey(
        "registrations.EntryPlayer",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assisted_match_events",
    )
    goalkeeper = models.ForeignKey(
        "registrations.EntryPlayer",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="saved_match_events",
    )
    linked_event = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="linked_match_events",
    )
    shot_outcome = models.CharField(
        max_length=16,
        choices=[*ShotOutcome.choices, ("scored", "Scored"), ("missed", "Missed")],
        null=True,
        blank=True,
    )
    goal_kind = models.CharField(max_length=24, choices=GoalKind.choices, null=True, blank=True)
    restart_kind = models.CharField(
        max_length=24, choices=RestartKind.choices, null=True, blank=True
    )
    shootout_number = models.PositiveSmallIntegerField(null=True, blank=True)
    card_reason = models.CharField(max_length=64, null=True, blank=True)
    reason_note = models.CharField(max_length=500, blank=True)
    period = models.CharField(max_length=24, choices=Period.choices, null=True, blank=True)
    clock_ms = models.PositiveBigIntegerField(null=True, blank=True)
    minute = models.PositiveSmallIntegerField(null=True, blank=True)
    second = models.PositiveSmallIntegerField(null=True, blank=True)
    client_created_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    needs_review = models.BooleanField(default=False)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.JUDGE)
    target_event = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="revisions",
    )
    derived_from_event = models.OneToOneField(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="generated_dismissal",
    )

    class Meta:
        ordering = ["match_id", "seq"]
        constraints = [
            models.UniqueConstraint(fields=["match", "seq"], name="matches_event_seq_uq"),
            models.UniqueConstraint(
                fields=["match", "device_id", "client_seq"],
                condition=Q(device_id__isnull=False, client_seq__isnull=False),
                name="matches_event_device_seq_uq",
            ),
            models.CheckConstraint(condition=Q(seq__gte=1), name="matches_event_seq_positive_ck"),
            models.CheckConstraint(
                condition=Q(client_seq__isnull=True) | Q(client_seq__gte=1),
                name="matches_event_client_seq_positive_ck",
            ),
            models.CheckConstraint(
                condition=~Q(type__in=["void", "review_ok"]) | Q(target_event__isnull=False),
                name="matches_event_target_required_ck",
            ),
            models.CheckConstraint(
                condition=Q(
                    type__in=[
                        "shot",
                        "own_goal",
                        "penalty_awarded",
                        "shootout_kick",
                        "foul",
                        "offside",
                        "restart",
                        "injury",
                        "yellow",
                        "red",
                        "sub",
                        "period_start",
                        "period_end",
                        "pause",
                        "resume",
                        "finish",
                        "void",
                        "review_ok",
                        "note",
                    ]
                ),
                name="matches_event_type_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(minute__isnull=True) | Q(minute__gte=0),
                name="matches_event_minute_nonnegative_ck",
            ),
            models.CheckConstraint(
                condition=Q(second__isnull=True) | Q(second__gte=0, second__lte=59),
                name="matches_event_second_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(shot_outcome__isnull=True)
                | Q(
                    shot_outcome__in=[
                        "goal",
                        "saved",
                        "blocked",
                        "off_target",
                        "woodwork",
                        "scored",
                        "missed",
                    ]
                ),
                name="matches_event_shot_outcome_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(goal_kind__isnull=True)
                | Q(goal_kind__in=["open_play", "penalty", "direct_free_kick", "other_set_piece"]),
                name="matches_event_goal_kind_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(restart_kind__isnull=True)
                | Q(
                    restart_kind__in=[
                        "corner",
                        "direct_free_kick",
                        "indirect_free_kick",
                        "throw_in",
                        "goal_kick",
                        "kickoff",
                    ]
                ),
                name="matches_event_restart_kind_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(target_event__isnull=True) | ~Q(target_event=F("id")),
                name="matches_event_not_self_target_ck",
            ),
            models.CheckConstraint(
                condition=Q(derived_from_event__isnull=True) | Q(type="red"),
                name="matches_derived_dismissal_must_be_red_ck",
            ),
        ]

    def __str__(self) -> str:
        """Показывает номер события и его тип."""
        return f"{self.match_id}:{self.seq} {self.type}"

    def clean(self):
        """Проверяет принадлежность события матчу, команде и игроку."""
        error = event_relation_error(
            match_id=self.match_id,
            target_match_id=self.target_event.match_id
            if self.target_event_id and self.match_id
            else None,
            source_match_id=self.derived_from_event.match_id
            if self.derived_from_event_id and self.match_id
            else None,
            source_id=self.derived_from_event_id,
            event_id=self.pk,
            entry_id=self.entry_id,
            entry_tournament_id=self.entry.tournament_id
            if self.entry_id and self.match_id
            else None,
            match_tournament_id=self.match.tournament_id
            if self.match_id and self.entry_id
            else None,
            player_entry_id=self.player.entry_id if self.player_id and self.entry_id else None,
            related_entry_id=self.related_player.entry_id
            if self.related_player_id and self.entry_id
            else None,
            assistant_entry_id=self.assistant.entry_id
            if self.assistant_id and self.entry_id
            else None,
            goalkeeper_entry_id=self.goalkeeper.entry_id
            if self.goalkeeper_id and self.match_id
            else None,
            participants={self.match.home_entry_id, self.match.away_entry_id}
            if self.match_id and self.goalkeeper_id
            else set(),
            linked_match_id=self.linked_event.match_id
            if self.linked_event_id and self.match_id
            else None,
        )
        if error:
            raise ValidationError(error)
