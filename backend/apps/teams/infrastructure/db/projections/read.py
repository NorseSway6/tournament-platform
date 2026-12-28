from apps.teams.application.dto import (
    PersonView,
    PlayerEntry,
    PublicPlayer,
    PublicRosterPlayer,
    PublicTeam,
    TeamMembership,
    TeamRecord,
    TournamentMembership,
)
from apps.teams.infrastructure.db.repository.photos import public_player_photo_url


def team_record(team):
    user = team.captain
    return TeamRecord(
        team.id,
        team.name,
        team.city,
        team.captain_id,
        PersonView(user.id, user.display_name or user.get_full_name() or user.username),
    )


def public_team_view(team):
    record = team_record(team)
    entries = []
    for entry in team.public_entries:
        tournament = entry.tournament
        players = [
            PublicRosterPlayer(
                member.player_id,
                member.player.first_name,
                member.player.last_name,
                member.player.middle_name,
                member.number,
                public_player_photo_url(member.player),
            )
            for member in entry.public_players
        ]
        entries.append(
            TeamMembership(
                tournament.id,
                tournament.slug,
                tournament.name,
                tournament.status,
                entry.status,
                players,
            )
        )
    return PublicTeam(
        record.id, record.name, record.city, record.captain_id, record.captain, entries
    )


def public_player_view(player):
    entries = []
    for member in player.public_memberships:
        team, tournament = member.entry.team, member.entry.tournament
        entries.append(
            PlayerEntry(
                member.entry_id,
                member.number,
                member.status,
                PersonView(team.id, team.name),
                TournamentMembership(
                    tournament.id, tournament.slug, tournament.name, tournament.status
                ),
            )
        )
    return PublicPlayer(
        player.id,
        player.first_name,
        player.last_name,
        player.middle_name,
        " ".join(
            part for part in (player.last_name, player.first_name, player.middle_name) if part
        ),
        public_player_photo_url(player),
        entries,
    )
