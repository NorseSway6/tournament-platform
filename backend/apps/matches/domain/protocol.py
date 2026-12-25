def normalize_event_clock(event_data: dict) -> None:
    if event_data["clock_ms"] is None and (
        event_data["minute"] is not None or event_data["second"] is not None
    ):
        event_data["clock_ms"] = (event_data["minute"] or 0) * 60_000 + (
            event_data["second"] or 0
        ) * 1_000
    if event_data["clock_ms"] is not None:
        event_data["minute"] = event_data["clock_ms"] // 60_000
        event_data["second"] = (event_data["clock_ms"] % 60_000) // 1_000


def same_event(existing, match_id: int, data: dict) -> bool:
    fields = {
        "device_id": "device_id",
        "client_seq": "client_seq",
        "type": "type",
        "entry_id": "entry_id",
        "player_id": "entry_player_id",
        "related_player_id": "related_entry_player_id",
        "assistant_id": "assistant_entry_player_id",
        "goalkeeper_id": "goalkeeper_entry_player_id",
        "linked_event_id": "linked_event_id",
        "shot_outcome": "shot_outcome",
        "goal_kind": "goal_kind",
        "restart_kind": "restart_kind",
        "shootout_number": "shootout_number",
        "card_reason": "reason_code",
        "period": "period",
        "clock_ms": "clock_ms",
        "needs_review": "needs_review",
        "minute": "minute",
        "second": "second",
        "client_created_at": "client_created_at",
        "target_event_id": "target_event_id",
    }
    return (
        existing.match_id == match_id
        and existing.reason_note == (data["reason_note"] or "")
        and all(getattr(existing, field) == data.get(key) for field, key in fields.items())
    )
