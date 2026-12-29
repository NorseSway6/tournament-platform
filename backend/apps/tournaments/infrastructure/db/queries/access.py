from apps.identity_access.application.actor import ActorContext
from apps.identity_access.domain.access import is_platform_admin
from apps.organizations.infrastructure.db.queries.access import (
    is_organization_organizer,
    organizer_membership,
)
from apps.tournaments.models import Group, Round, Stage, Tournament, TournamentMember


def is_tournament_organizer(user) -> bool:
    return TournamentMember.objects.filter(
        user_id=user.pk, role=TournamentMember.Role.ORGANIZER
    ).exists()


def has_tournament_access(user, tournament) -> bool:
    return bool(
        is_platform_admin(user)
        or is_organization_organizer(user, tournament.organization_id)
        or TournamentMember.objects.filter(
            user_id=user.pk, tournament=tournament, role=TournamentMember.Role.ORGANIZER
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


def tournament_scope(actor: ActorContext, tournament_id: int) -> bool | None:
    organization_id = (
        Tournament.objects.filter(pk=tournament_id)
        .values_list("organization_id", flat=True)
        .first()
    )
    if organization_id is None:
        return None
    return (
        actor.is_platform_admin
        or organizer_membership(actor.user_id, organization_id)
        or TournamentMember.objects.filter(
            user_id=actor.user_id, tournament_id=tournament_id, role=TournamentMember.Role.ORGANIZER
        ).exists()
    )


def stage_tournament_id(stage_id: int) -> int | None:
    return Stage.objects.filter(pk=stage_id).values_list("tournament_id", flat=True).first()


def group_stage_id(group_id: int) -> int | None:
    return Group.objects.filter(pk=group_id).values_list("stage_id", flat=True).first()


def round_stage_id(round_id: int) -> int | None:
    return Round.objects.filter(pk=round_id).values_list("stage_id", flat=True).first()
