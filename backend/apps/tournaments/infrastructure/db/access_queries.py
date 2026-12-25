from apps.identity_access.domain.access import is_platform_admin
from apps.organizations.infrastructure.db.access_queries import is_organization_organizer
from apps.tournaments.models import Group, Round, Stage, Tournament, TournamentMember


def is_tournament_organizer(user) -> bool:
    return TournamentMember.objects.filter(user=user, role=TournamentMember.Role.ORGANIZER).exists()


def has_tournament_access(user, tournament) -> bool:
    return bool(
        is_platform_admin(user)
        or is_organization_organizer(user, tournament.organization_id)
        or TournamentMember.objects.filter(
            user=user, tournament=tournament, role=TournamentMember.Role.ORGANIZER
        ).exists()
    )


def tournament_by_id(tournament_id):
    return Tournament.objects.filter(pk=tournament_id).first()


def stage_by_id(stage_id):
    return Stage.objects.filter(pk=stage_id).only("tournament_id").first()


def group_by_id(group_id):
    return Group.objects.filter(pk=group_id).only("stage_id").first()


def round_by_id(round_id):
    return Round.objects.filter(pk=round_id).only("stage_id").first()
