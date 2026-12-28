from apps.matches.domain.event import EventClock


def normalize_event_clock(event_data: dict) -> None:
    clock = EventClock(
        event_data["clock_ms"], event_data["minute"], event_data["second"]
    ).normalized()
    event_data.update(clock_ms=clock.milliseconds, minute=clock.minute, second=clock.second)
