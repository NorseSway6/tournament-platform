from django.db.models import Q


def organizer_organizations(user_id: int, is_admin: bool) -> list[dict]:
    from apps.organizations.models import Organization, OrganizationMember
    from apps.tournaments.models import Tournament, TournamentMember

    organization_ids = set(
        OrganizationMember.objects.filter(
            user_id=user_id, role=OrganizationMember.Role.ORGANIZER
        ).values_list("organization_id", flat=True)
    )
    tournament_ids = set(
        TournamentMember.objects.filter(
            user_id=user_id, role=TournamentMember.Role.ORGANIZER
        ).values_list("tournament_id", flat=True)
    )
    if is_admin:
        org_rows = list(Organization.objects.order_by("name", "id"))
        accessible_tournaments = Tournament.objects.select_related("organization").order_by(
            "name", "id"
        )
    else:
        organization_ids.update(
            Tournament.objects.filter(pk__in=tournament_ids).values_list(
                "organization_id", flat=True
            )
        )
        org_rows = list(Organization.objects.filter(pk__in=organization_ids).order_by("name", "id"))
        accessible_tournaments = (
            Tournament.objects.select_related("organization")
            .filter(Q(organization_id__in=organization_ids) | Q(pk__in=tournament_ids))
            .distinct()
            .order_by("name", "id")
        )
    tournaments_by_org: dict[int, list[dict]] = {}
    for tournament in accessible_tournaments:
        tournaments_by_org.setdefault(tournament.organization_id, []).append(
            {
                "id": tournament.id,
                "slug": tournament.slug,
                "name": tournament.name,
                "status": tournament.status,
            }
        )
    organizations = [
        {
            "id": organization.id,
            "slug": organization.slug,
            "name": organization.name,
            "city": organization.city,
            "timezone": organization.timezone,
            "tournaments": tournaments_by_org.get(organization.id, []),
        }
        for organization in org_rows
    ]

    return organizations
