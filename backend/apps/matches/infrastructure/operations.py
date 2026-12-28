"""Django-реализация публичных операций модуля."""

from apps.matches.application.dto import MatchCard, MatchDetail, MatchIdentity, MatchPage
from apps.matches.application.use_cases.append_event import AppendMatchEvent
from apps.matches.application.use_cases.correct_event import CorrectMatchEvent
from apps.matches.application.use_cases.lifecycle import MatchLifecycle
from apps.matches.infrastructure.db.projections.read import event_view, match_card, match_detail
from apps.matches.infrastructure.db.queries.matches import (
    assigned_match_ids,
    get_match_event_feed,
    get_match_for_statistics,
    get_match_for_viewer,
    get_organizer_match,
    matches_for_captain_date,
    matches_for_date,
    organizer_matches,
    parse_timezone_name,
    public_matches,
    public_matches_for_local_date,
)


class DjangoMatchesOperations:
    def __init__(
        self,
        append_event: AppendMatchEvent,
        correction: CorrectMatchEvent,
        lifecycle: MatchLifecycle,
    ):
        self.acquire_match_lease = lifecycle.acquire
        self.cancel_organizer_match = lifecycle.cancel
        self.close_organizer_live_match = lifecycle.close
        self.confirm_match = lifecycle.confirm
        self.open_organizer_match_lineups = lifecycle.open_lineups
        self.postpone_organizer_match = lifecycle.postpone
        self.release_match_lease = lifecycle.release
        self.renew_match_lease = lifecycle.renew
        self.set_organizer_match_technical_result = lifecycle.technical
        self.takeover_match_lease = lifecycle.takeover
        self.append_match_event = append_event.execute
        self.append_match_events = append_event.execute_batch
        self.correct_organizer_match_event = correction.execute

    assigned_match_ids = staticmethod(assigned_match_ids)
    parse_timezone_name = staticmethod(parse_timezone_name)

    @staticmethod
    def get_match_for_viewer(match_id, user=None) -> MatchDetail | None:
        row = get_match_for_viewer(match_id, user)
        return match_detail(row) if row else None

    @staticmethod
    def get_organizer_match(match_id) -> MatchDetail | None:
        row = get_organizer_match(match_id)
        return match_detail(row) if row else None

    @staticmethod
    def get_match_for_statistics(match_id, user=None) -> MatchIdentity | None:
        row = get_match_for_statistics(match_id, user)
        return MatchIdentity(row.id) if row else None

    @staticmethod
    def get_match_event_feed(match_id, after_seq, user=None):
        result = get_match_event_feed(match_id, after_seq, user)
        if result is not None:
            result["items"] = [event_view(event) for event in result["items"]]
        return result

    @staticmethod
    def public_matches(*, page=1, page_size=20, **filters) -> MatchPage:
        rows = public_matches(**filters)
        return MatchPage(
            [match_card(row) for row in rows[(page - 1) * page_size : page * page_size]],
            rows.count(),
            page,
            page_size,
        )

    @staticmethod
    def organizer_matches(tournament_id, *, page=1, page_size=20, **filters) -> MatchPage:
        rows = organizer_matches(tournament_id, **filters)
        return MatchPage(
            [match_card(row) for row in rows[(page - 1) * page_size : page * page_size]],
            rows.count(),
            page,
            page_size,
        )

    @staticmethod
    def matches_for_captain_date(match_date, captain_id, *, timezone_name=None) -> list[MatchCard]:
        return [
            match_card(row)
            for row in matches_for_captain_date(match_date, captain_id, timezone_name=timezone_name)
        ]

    @staticmethod
    def matches_for_date(match_date, match_ids=None, *, timezone_name=None) -> list[MatchCard]:
        return [
            match_card(row)
            for row in matches_for_date(match_date, match_ids, timezone_name=timezone_name)
        ]

    @staticmethod
    def public_matches_for_local_date(match_date, timezone_name=None) -> list[MatchCard]:
        return [match_card(row) for row in public_matches_for_local_date(match_date, timezone_name)]
