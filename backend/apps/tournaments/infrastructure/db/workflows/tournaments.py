from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q

from apps.common.errors import ConflictError, DomainValidationError, NotFoundError
from apps.organizations.infrastructure.db.models import Organization, OrganizationMember
from apps.tournaments.domain.policies import (
    _validate_dates as _validate_dates,
)
from apps.tournaments.domain.policies import (
    _validate_regulation as _validate_regulation,
)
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


def create_organizer_tournament(data: dict) -> Tournament:
    """Создаёт турнир в организации, явно выбранной клиентом."""
    _validate_dates(data)
    _validate_regulation(data.get("regulation", {}))
    organization_id = data.pop("organization_id", None)
    organization = Organization.objects.filter(pk=organization_id).first()
    if organization is None:
        raise NotFoundError("Organization not found")
    data["status"] = Tournament.Status.DRAFT
    try:
        with transaction.atomic():
            tournament = Tournament(organization=organization, **data)
            tournament.full_clean()
            tournament.save()
            return tournament
    except ValidationError as error:
        raise DomainValidationError(
            "Tournament validation failed", validation_error=error
        ) from error
    except IntegrityError as error:
        raise ConflictError(
            "Tournament slug already exists for this organization", code="slug_taken"
        ) from error


def update_organizer_tournament(tournament_id: int, data: dict) -> Tournament:
    """Частично обновляет поля турнира, сохраняя при этом его структуру."""
    if not data:
        raise DomainValidationError("At least one field must be provided")
    if "status" in data or "regulation" in data:
        raise DomainValidationError(
            "Use the explicit transition or regulation endpoints for these fields"
        )
    try:
        with transaction.atomic():
            tournament = Tournament.objects.select_for_update().get(pk=tournament_id)
            proposed_dates = {
                "starts_on": data.get("starts_on", tournament.starts_on),
                "ends_on": data.get("ends_on", tournament.ends_on),
            }
            _validate_dates(proposed_dates)
            for field, value in data.items():
                setattr(tournament, field, value)
            tournament.full_clean()
            tournament.save()
            return tournament
    except Tournament.DoesNotExist:
        return _organizer_tournament(tournament_id)
    except ValidationError as error:
        raise DomainValidationError(
            "Tournament validation failed", validation_error=error
        ) from error
    except IntegrityError as error:
        raise ConflictError(
            "Tournament slug already exists for this organization", code="slug_taken"
        ) from error


def delete_organizer_tournament(tournament_id: int) -> None:
    """Удаляет турнир только до появления заявок и матчей."""
    tournament = _organizer_tournament(tournament_id)
    if tournament.entries.exists() or tournament.matches.exists():
        raise ConflictError(
            "Tournament with entries or matches cannot be deleted", code="tournament_in_use"
        )
    tournament.delete()


def organizer_entries(tournament_id: int) -> list:
    """Содержит список заявок на участие с указанием команды, капитана и численности активного состава."""
    tournament = _organizer_tournament(tournament_id)
    return list(
        tournament.entries.select_related("team", "team__captain")
        .annotate(player_count=Count("players", filter=Q(players__status="active")))
        .order_by("submitted_at", "id")
    )
