from typing import Protocol

from apps.standings_stats.domain.snapshots import EventSnapshot, MatchSnapshot


class MatchStatisticsCalculator(Protocol):
    def __call__(self, match: MatchSnapshot, events: list[EventSnapshot]) -> dict: ...


TEAM_COUNTERS = (
    "goals",
    "own_goals",
    "assists",
    "shots_total",
    "shots_on_target",
    "shots_off_target",
    "shots_blocked",
    "saves",
    "yellow_cards",
    "red_cards",
    "fouls",
    "offsides",
    "penalties_awarded",
    "penalties_taken",
    "penalties_scored",
    "injuries",
    "corners",
    "direct_free_kicks",
    "indirect_free_kicks",
    "throw_ins",
    "goal_kicks",
    "kickoffs",
    "shootout_attempts",
    "shootout_goals",
)
PLAYER_COUNTERS = (
    "goals",
    "own_goals",
    "assists",
    "shots_total",
    "shots_on_target",
    "shots_off_target",
    "shots_blocked",
    "saves",
    "yellow_cards",
    "red_cards",
    "fouls",
    "offsides",
    "shootout_attempts",
    "shootout_goals",
)


def calculate_statistics(match: MatchSnapshot, events: list[EventSnapshot]) -> dict:
    """Считает командную и индивидуальную статистику из действующих событий протокола."""
    entries = {
        match.home_entry_id: match.home_entry,
        match.away_entry_id: match.away_entry,
    }
    team_stats = {
        entry_id: dict.fromkeys(TEAM_COUNTERS, 0) for entry_id in entries if entry_id is not None
    }
    player_stats: dict[tuple[int, int], dict] = {}

    def player_bucket(entry_id, entry_player):
        if entry_player is None:
            return None
        key = (entry_id, entry_player.id)
        if key not in player_stats:
            player_stats[key] = {
                "entry_id": entry_id,
                "player": entry_player,
                **dict.fromkeys(PLAYER_COUNTERS, 0),
            }
        return player_stats[key]

    shootout_kicks = []
    shootout_score = {entry_id: 0 for entry_id in entries if entry_id is not None}
    for event in events:
        entry_id = event.entry_id
        if event.type == "shot":
            team = team_stats[entry_id]
            team["shots_total"] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player["shots_total"] += 1
            if event.shot_outcome in ("goal", "saved"):
                team["shots_on_target"] += 1
                if player:
                    player["shots_on_target"] += 1
            elif event.shot_outcome in (
                "off_target",
                "woodwork",
            ):
                team["shots_off_target"] += 1
                if player:
                    player["shots_off_target"] += 1
            elif event.shot_outcome == "blocked":
                team["shots_blocked"] += 1
                if player:
                    player["shots_blocked"] += 1

            if event.shot_outcome == "goal":
                team["goals"] += 1
                if player:
                    player["goals"] += 1
                if event.assistant_id:
                    team["assists"] += 1
                    player_bucket(entry_id, event.assistant)["assists"] += 1
            elif event.shot_outcome == "saved":
                defending_entry_id = (
                    match.away_entry_id if entry_id == match.home_entry_id else match.home_entry_id
                )
                team_stats[defending_entry_id]["saves"] += 1
                keeper = player_bucket(defending_entry_id, event.goalkeeper)
                if keeper:
                    keeper["saves"] += 1
            if event.linked_event_id:
                team["penalties_taken"] += 1
                if event.shot_outcome == "goal":
                    team["penalties_scored"] += 1
        elif event.type == "own_goal":
            team_stats[entry_id]["own_goals"] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player["own_goals"] += 1
            scoring_entry_id = (
                match.away_entry_id if entry_id == match.home_entry_id else match.home_entry_id
            )
            team_stats[scoring_entry_id]["goals"] += 1
        elif event.type == "penalty_awarded":
            team_stats[entry_id]["penalties_awarded"] += 1
        elif event.type == "shootout_kick":
            team = team_stats[entry_id]
            team["shootout_attempts"] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player["shootout_attempts"] += 1
            scored = event.shot_outcome == "scored"
            if scored:
                shootout_score[entry_id] += 1
                team["shootout_goals"] += 1
                if player:
                    player["shootout_goals"] += 1
            shootout_kicks.append(event)
        elif event.type in ("yellow", "red"):
            counter = "yellow_cards" if event.type == "yellow" else "red_cards"
            team_stats[entry_id][counter] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player[counter] += 1
        elif event.type == "foul":
            team_stats[entry_id]["fouls"] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player["fouls"] += 1
        elif event.type == "offside":
            team_stats[entry_id]["offsides"] += 1
            player = player_bucket(entry_id, event.player)
            if player:
                player["offsides"] += 1
        elif event.type == "injury":
            team_stats[entry_id]["injuries"] += 1
        elif event.type == "restart":
            counter = {
                "corner": "corners",
                "direct_free_kick": "direct_free_kicks",
                "indirect_free_kick": "indirect_free_kicks",
                "throw_in": "throw_ins",
                "goal_kick": "goal_kicks",
                "kickoff": "kickoffs",
            }[event.restart_kind]
            team_stats[entry_id][counter] += 1

    def side(entry_id):
        entry = entries[entry_id]
        if entry is None:
            return {
                "entry_id": None,
                "team_name": None,
                "stats": dict.fromkeys(TEAM_COUNTERS, 0),
                "players": [],
            }
        players = sorted(
            (item for item in player_stats.values() if item["entry_id"] == entry_id),
            key=lambda item: (item["player"].number, item["player"].id),
        )
        return {
            "entry_id": entry_id,
            "team_name": entry.team_name,
            "stats": team_stats[entry_id],
            "players": players,
        }

    return {
        "match_id": match.id,
        "home": side(match.home_entry_id),
        "away": side(match.away_entry_id),
        "shootout": {
            "home_score": shootout_score.get(match.home_entry_id, 0),
            "away_score": shootout_score.get(match.away_entry_id, 0),
            "kicks": shootout_kicks,
        },
    }
