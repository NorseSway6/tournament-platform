from dataclasses import fields

from apps.organizations.application.dto import MemberRecord, OrganizationRecord


def organization_record(row):
    return OrganizationRecord(
        **{field.name: getattr(row, field.name) for field in fields(OrganizationRecord)}
    )


def member_record(row):
    user = row.user
    return MemberRecord(
        row.id,
        row.user_id,
        user.username,
        user.display_name or user.get_full_name() or user.username,
        user.email,
        row.role,
        row.created_at,
    )
