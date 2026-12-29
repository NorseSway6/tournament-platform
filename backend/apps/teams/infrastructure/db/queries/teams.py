from django.db.models import Prefetch, Q, QuerySet

from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.infrastructure.db.models import Player, Team
from apps.tournaments.infrastructure.db.models import Tournament
from apps.tournaments.infrastructure.db.queries.public import PUBLIC_STATUSES


def _visible_entries() -> QuerySet[TournamentEntry]:
    """Возвращает принятые заявки в турнирах, доступных публичному API."""
    return TournamentEntry.objects.filter(
        status=TournamentEntry.Status.ACCEPTED,
        tournament__visibility=Tournament.Visibility.PUBLIC,
        tournament__status__in=PUBLIC_STATUSES,
    ).select_related("tournament")


def _entries_with_public_players() -> QuerySet[TournamentEntry]:
    """Загружает активный ростер вместе с публичной заявкой команды."""
    visible_entries = _visible_entries().prefetch_related(
        Prefetch(
            "players",
            queryset=EntryPlayer.objects.filter(status=EntryPlayer.Status.ACTIVE)
            .select_related("player")
            .order_by("number", "id"),
            to_attr="public_players",
        )
    )
    return visible_entries


def _public_teams(*, include_players: bool = True) -> QuerySet[Team]:
    """Возвращает команды с заявками в публичных турнирах."""
    visible_entries = _visible_entries()
    queryset = Team.objects.filter(entries__in=visible_entries).select_related("captain").distinct()
    if include_players:
        queryset = queryset.prefetch_related(
            Prefetch("entries", queryset=_entries_with_public_players(), to_attr="public_entries")
        )
    return queryset


def public_team(team_id: int) -> Team | None:
    """Ищет команду и её ростеры в принятых публичных заявках."""
    return _public_teams().filter(pk=team_id).first()


def public_player(player_id: int) -> Player | None:
    """Ищет игрока, участвующего в публичном составе"""
    visible_memberships: QuerySet[EntryPlayer] = (
        EntryPlayer.objects.filter(
            status=EntryPlayer.Status.ACTIVE,
            entry__status=TournamentEntry.Status.ACCEPTED,
            entry__tournament__visibility=Tournament.Visibility.PUBLIC,
            entry__tournament__status__in=PUBLIC_STATUSES,
        )
        .select_related("entry__team", "entry__tournament")
        .order_by("entry__tournament__starts_on", "entry__tournament_id", "entry_id")
    )
    return (
        Player.objects.filter(pk=player_id, entry_memberships__in=visible_memberships)
        .prefetch_related(
            Prefetch(
                "entry_memberships",
                queryset=visible_memberships,
                to_attr="public_memberships",
            )
        )
        .first()
    )


def public_search(query: str, *, limit: int = 10) -> dict[str, list]:
    """Ищет команды и игроков только среди публичных турнирных заявок."""
    term = query.strip()
    if not term:
        return {"teams": [], "players": []}

    teams = list(
        _public_teams(include_players=False)
        .filter(Q(name__icontains=term) | Q(city__icontains=term))
        .order_by("name", "id")[:limit]
    )
    visible_memberships = EntryPlayer.objects.filter(
        status=EntryPlayer.Status.ACTIVE,
        entry__status=TournamentEntry.Status.ACCEPTED,
        entry__tournament__visibility=Tournament.Visibility.PUBLIC,
        entry__tournament__status__in=PUBLIC_STATUSES,
    )
    players = list(
        Player.objects.filter(entry_memberships__in=visible_memberships)
        .filter(
            Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(middle_name__icontains=term)
        )
        .distinct()
        .order_by("last_name", "first_name", "id")[:limit]
    )
    return {"teams": teams, "players": players}


def list_captain_teams(captain_id: int) -> list[Team]:
    """Возвращает команды капитана вместе с публичными заявками."""
    return list(
        Team.objects.filter(captain_id=captain_id).select_related("captain").order_by("name", "id")
    )
