from django.contrib import admin

from apps.audit.models import ProtocolCorrectionAudit


@admin.register(ProtocolCorrectionAudit)
class ProtocolCorrectionAuditAdmin(admin.ModelAdmin):
    list_display = (
        "match",
        "target_event",
        "organization",
        "actor_reference",
        "created_at",
    )
    list_filter = ("organization", "created_at")
    search_fields = ("reason", "actor_reference", "match__id")
    readonly_fields = tuple(field.name for field in ProtocolCorrectionAudit._meta.fields)
