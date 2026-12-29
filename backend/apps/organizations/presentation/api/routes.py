from django.http import HttpRequest
from ninja import Router, Status
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.identity_access.presentation.api.dependencies import access_token_auth, request_user_id
from apps.organizations.presentation.api.access import (
    organization_organizer_auth,
    require_organizer_organization,
)
from apps.organizations.presentation.api.schemas import (
    OrganizationCreateIn,
    OrganizationListOut,
    OrganizationMemberAddIn,
    OrganizationMemberListOut,
    OrganizationMemberOut,
    OrganizationOut,
    OrganizationPatchIn,
)
from bootstrap.container import organizations_operations

router = Router(tags=["Organizer — organizations"], auth=organization_organizer_auth)
public_router = Router(tags=["Organizations"])


@public_router.get(
    "/{slug}",
    response=api_response(OrganizationOut),
    operation_id="apps_organizations_api_routes_organization_by_slug",
)
@cache_public_result(300)
def organization_by_slug(request: HttpRequest, slug: str):
    """Возвращает публичную страницу организации по slug."""
    organization = organizations_operations.get_organization_by_slug(slug)
    if organization is None:
        raise HttpError(404, "Organization not found")
    return organization


@router.get(
    "/organizations",
    response=api_response(OrganizationListOut),
    operation_id="apps_organizations_api_routes_organizations_list",
)
def organizations_list(request: HttpRequest):
    """Возвращает организации для выбора организатором"""
    items = list(organizations_operations.list_organizations(request_user_id(request)))
    return {"items": items, "total": len(items)}


@router.post(
    "/organizations",
    response=api_response({201: OrganizationOut}),
    auth=access_token_auth,
    operation_id="apps_organizations_api_routes_organization_create",
)
def organization_create(request: HttpRequest, payload: OrganizationCreateIn):
    """Создает организацию и делает создателя её организатором."""
    organization = organizations_operations.create_organization(
        payload.model_dump(), creator_id=request_user_id(request)
    )
    return Status(201, organization)


@router.get(
    "/organizations/{organization_id}/members",
    response=api_response(OrganizationMemberListOut),
    operation_id="apps_organizations_api_routes_organization_members_list",
)
def organization_members_list(request: HttpRequest, organization_id: int):
    """Возвращает участников организации и их роли."""
    require_organizer_organization(request, organization_id)
    items = list(organizations_operations.list_organization_members(organization_id))
    return {"items": items, "total": len(items)}


@router.post(
    "/organizations/{organization_id}/members",
    response=api_response({200: OrganizationMemberOut, 201: OrganizationMemberOut}),
    operation_id="apps_organizations_api_routes_organization_member_add",
)
def organization_member_add(
    request: HttpRequest, organization_id: int, payload: OrganizationMemberAddIn
):
    """Добавляет участника по username или email."""
    require_organizer_organization(request, organization_id)
    member, created = organizations_operations.add_organization_member(
        organization_id, payload.identifier, payload.role
    )
    return Status(201 if created else 200, member)


@router.delete(
    "/organizations/{organization_id}/members/{member_id}",
    response=api_response({204: None}),
    operation_id="apps_organizations_api_routes_organization_member_remove",
)
def organization_member_remove(request: HttpRequest, organization_id: int, member_id: int):
    """Удаляет участника, запрещая удалить последнего организатора."""
    require_organizer_organization(request, organization_id)
    organizations_operations.remove_organization_member(organization_id, member_id)
    return Status(204, None)


@router.patch(
    "/organizations/{organization_id}",
    response=api_response(OrganizationOut),
    operation_id="apps_organizations_api_routes_organization_patch",
)
def organization_patch(request: HttpRequest, organization_id: int, payload: OrganizationPatchIn):
    """Частично изменяет поля существующей организации"""
    require_organizer_organization(request, organization_id)
    return organizations_operations.update_organization(
        organization_id, payload.model_dump(exclude_unset=True)
    )


@router.delete(
    "/organizations/{organization_id}",
    response=api_response({204: None}),
    operation_id="apps_organizations_api_routes_organization_delete",
)
def organization_delete(request: HttpRequest, organization_id: int):
    """Удаляет организацию, если нет защищённых ссылок на нее"""
    require_organizer_organization(request, organization_id)
    organizations_operations.delete_organization(organization_id)
    return Status(204, None)
