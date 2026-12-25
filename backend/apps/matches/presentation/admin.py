from django.contrib import admin

from apps.matches.infrastructure.db.models import Match, MatchEvent
from apps.registrations.models import MatchLineup


class MatchLineupInline(admin.TabularInline):
    model = MatchLineup
    extra = 0
    autocomplete_fields = ("entry",)
    fields = ("entry", "status", "comment", "reject_reason")
    show_change_link = True


class MatchEventInline(admin.TabularInline):
    model = MatchEvent
    extra = 0
    can_delete = False
    fields = (
        "id",
        "seq",
        "type",
        "entry",
        "player",
        "related_player",
        "assistant",
        "goalkeeper",
        "linked_event",
        "shot_outcome",
        "goal_kind",
        "restart_kind",
        "shootout_number",
        "card_reason",
        "reason_note",
        "derived_from_event",
        "period",
        "clock_ms",
        "minute",
        "second",
        "needs_review",
        "source",
        "created_at",
    )
    readonly_fields = fields
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        """Запрещает вручную добавлять события через inline матча"""
        return False


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "tournament",
        "stage",
        "round",
        "home_entry",
        "away_entry",
        "scheduled_at",
        "status",
    )
    list_filter = ("status", "result_type", "tournament", "stage", "venue")
    search_fields = (
        "tournament__name",
        "home_entry__team__name",
        "away_entry__team__name",
        "venue__name",
    )
    autocomplete_fields = (
        "tournament",
        "stage",
        "round",
        "home_entry",
        "away_entry",
        "venue",
    )
    readonly_fields = ("scheduled_end",)
    date_hierarchy = "scheduled_at"
    list_select_related = (
        "tournament",
        "stage",
        "round",
        "home_entry__team",
        "away_entry__team",
        "venue",
    )
    inlines = (MatchLineupInline, MatchEventInline)


@admin.register(MatchEvent)
class MatchEventAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "match",
        "seq",
        "type",
        "entry",
        "player",
        "related_player",
        "assistant",
        "goalkeeper",
        "linked_event",
        "shot_outcome",
        "goal_kind",
        "restart_kind",
        "shootout_number",
        "card_reason",
        "reason_note",
        "derived_from_event",
        "device_id",
        "minute",
        "second",
        "period",
        "clock_ms",
        "needs_review",
        "source",
        "created_at",
    )
    list_filter = ("type", "match__tournament", "created_at")
    search_fields = (
        "match__id",
        "entry__team__name",
        "player__player__last_name",
        "player__player__first_name",
    )
    readonly_fields = (
        "id",
        "match",
        "seq",
        "client_seq",
        "type",
        "entry",
        "player",
        "minute",
        "second",
        "client_created_at",
        "created_at",
        "target_event",
        "assistant",
        "goalkeeper",
        "linked_event",
        "shot_outcome",
        "goal_kind",
        "restart_kind",
        "shootout_number",
        "card_reason",
        "reason_note",
        "derived_from_event",
    )
    list_select_related = (
        "match",
        "entry__team",
        "player__player",
        "assistant__player",
        "goalkeeper__player",
        "linked_event",
    )
