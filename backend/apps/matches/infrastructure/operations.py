"""Django-реализация публичных операций модуля."""

from functools import partial

from apps.audit.application.public import CorrectionWriter
from apps.matches.application.use_cases.append_event import AppendMatchEvent
from apps.matches.infrastructure.db.selectors import (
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
from apps.matches.infrastructure.db.workflows.organizer import (
    cancel_organizer_match,
    close_organizer_live_match,
    correct_organizer_match_event,
    open_organizer_match_lineups,
    postpone_organizer_match,
    set_organizer_match_technical_result,
)
from apps.matches.infrastructure.db.workflows.protocol import (
    acquire_match_lease,
    append_match_events,
    confirm_match,
    release_match_lease,
    renew_match_lease,
    takeover_match_lease,
)


class DjangoMatchesOperations:
    def __init__(self, append_event: AppendMatchEvent, correction_writer: CorrectionWriter):
        self.append_match_event = append_event.execute
        self.append_match_events = partial(append_match_events, append_event=append_event.execute)
        self.correct_organizer_match_event = partial(
            correct_organizer_match_event, correction_writer=correction_writer
        )

    acquire_match_lease = staticmethod(acquire_match_lease)
    assigned_match_ids = staticmethod(assigned_match_ids)
    cancel_organizer_match = staticmethod(cancel_organizer_match)
    close_organizer_live_match = staticmethod(close_organizer_live_match)
    confirm_match = staticmethod(confirm_match)
    get_match_event_feed = staticmethod(get_match_event_feed)
    get_match_for_statistics = staticmethod(get_match_for_statistics)
    get_match_for_viewer = staticmethod(get_match_for_viewer)
    get_organizer_match = staticmethod(get_organizer_match)
    matches_for_captain_date = staticmethod(matches_for_captain_date)
    matches_for_date = staticmethod(matches_for_date)
    open_organizer_match_lineups = staticmethod(open_organizer_match_lineups)
    organizer_matches = staticmethod(organizer_matches)
    parse_timezone_name = staticmethod(parse_timezone_name)
    postpone_organizer_match = staticmethod(postpone_organizer_match)
    public_matches = staticmethod(public_matches)
    public_matches_for_local_date = staticmethod(public_matches_for_local_date)
    release_match_lease = staticmethod(release_match_lease)
    renew_match_lease = staticmethod(renew_match_lease)
    set_organizer_match_technical_result = staticmethod(set_organizer_match_technical_result)
    takeover_match_lease = staticmethod(takeover_match_lease)
