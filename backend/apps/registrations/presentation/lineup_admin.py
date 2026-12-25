from django.contrib import admin

from apps.registrations.models import MatchLineup, MatchLineupPlayer


class MatchLineupPlayerInline(admin.TabularInline):
    model = MatchLineupPlayer
    extra = 0
    autocomplete_fields = ("entry_player",)
    fields = ("entry_player", "number_snapshot", "is_starter", "role")


@admin.register(MatchLineup)
class MatchLineupAdmin(admin.ModelAdmin):
    list_display = ("id", "match", "entry", "status")
    list_filter = ("status", "match__tournament", "match__stage")
    search_fields = ("match__tournament__name", "entry__team__name")
    autocomplete_fields = ("match", "entry")
    inlines = (MatchLineupPlayerInline,)
    list_select_related = ("match", "entry", "entry__team")


@admin.register(MatchLineupPlayer)
class MatchLineupPlayerAdmin(admin.ModelAdmin):
    list_display = ("entry_player", "lineup", "number_snapshot", "is_starter", "role")
    list_filter = ("is_starter", "role", "lineup__status", "lineup__match__tournament")
    search_fields = (
        "entry_player__player__last_name",
        "entry_player__player__first_name",
        "lineup__match__tournament__name",
    )
    autocomplete_fields = ("lineup", "entry_player")
    list_select_related = ("lineup", "entry_player", "entry_player__player")
