from apps.organizations.models import Organization, OrganizationMember


def organization_exists(organization_id: int) -> bool:
    return Organization.objects.filter(pk=organization_id).exists()


def is_organization_organizer(user, organization_id: int | None = None) -> bool:
    memberships = OrganizationMember.objects.filter(
        user=user, role=OrganizationMember.Role.ORGANIZER
    )
    if organization_id is not None:
        memberships = memberships.filter(organization_id=organization_id)
    return memberships.exists()
