from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from apps.common.errors import NotFoundError
from apps.organizations.infrastructure.db.models import Organization, OrganizationMember
from apps.tournaments.infrastructure.db.models import Tournament, TournamentMember


def _organizer_tournament(tournament_id: int) -> Tournament:
    """Находит турнир по ID; authorization scope will be added with identity access."""
    tournament = Tournament.objects.filter(pk=tournament_id).first()
    if tournament is None:
        raise NotFoundError("Tournament not found")
    return tournament


def list_organizer_tournaments(organization_id: int, user_id: int) -> list[Tournament]:
    """Возвращает турниры, вхожящие в область ответственности организатора, назначенного для вызывающего."""
    if not Organization.objects.filter(pk=organization_id).exists():
        raise NotFoundError("Organization not found")
    user_model = get_user_model()
    user = user_model.objects.filter(pk=user_id).only("is_superuser", "is_platform_admin").first()
    if user and (
        user.is_superuser
        or user.is_platform_admin
        or OrganizationMember.objects.filter(
            user_id=user_id,
            role=OrganizationMember.Role.ORGANIZER,
            organization_id=organization_id,
        ).exists()
    ):
        queryset = Tournament.objects.filter(organization_id=organization_id)
    else:
        granted_ids = TournamentMember.objects.filter(
            user_id=user_id,
            role=TournamentMember.Role.ORGANIZER,
            tournament__organization_id=organization_id,
        ).values_list("tournament_id", flat=True)
        queryset = Tournament.objects.filter(organization_id=organization_id, pk__in=granted_ids)
    return list(queryset.order_by("id"))


def get_organizer_tournament(tournament_id: int) -> Tournament:
    """Возвращает подробности турнира организатора."""
    return _organizer_tournament(tournament_id)


def organizer_entries(tournament_id: int) -> list:
    """Содержит список заявок на участие с указанием команды, капитана и численности активного состава."""
    tournament = _organizer_tournament(tournament_id)
    return list(
        tournament.entries.select_related("team", "team__captain")
        .annotate(player_count=Count("players", filter=Q(players__status="active")))
        .order_by("submitted_at", "id")
    )
