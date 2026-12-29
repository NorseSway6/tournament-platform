from apps.common.errors import DomainValidationError


def validate_roster_uniqueness(players: list[dict]) -> list[int]:
    numbers = [player["number"] for player in players]
    if len(numbers) != len(set(numbers)):
        raise DomainValidationError("Jersey numbers must be unique within the entry")
    player_ids = [player["player_id"] for player in players if player.get("player_id")]
    if len(player_ids) != len(set(player_ids)):
        raise DomainValidationError("A player can appear only once in the entry")

    return player_ids


def check_lineup(slots: list[tuple[bool, str, str]]) -> tuple[int, int, list[str]]:
    starters_count = sum(slot[0] for slot in slots)
    captains_count = sum(slot[1] == "captain" for slot in slots)
    issues = []
    if not slots:
        issues.append("Add at least one player to the lineup")
    if not starters_count:
        issues.append("Select at least one starter")
    if captains_count != 1:
        issues.append("Select exactly one lineup captain")
    if any(slot[2] != "active" for slot in slots):
        issues.append("Remove players who are no longer active in the team entry")
    return starters_count, captains_count, issues
