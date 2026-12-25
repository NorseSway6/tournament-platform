from django.contrib import admin

from apps.registrations.models import EntryPlayer, TournamentEntry


class EntryPlayerInline(admin.TabularInline):
    model = EntryPlayer
    extra = 0
    autocomplete_fields = ("player",)
    fields = ("player", "number", "status")


@admin.register(TournamentEntry)
class TournamentEntryAdmin(admin.ModelAdmin):
    list_display = ("team", "tournament", "status", "submitted_at", "decision_comment")
    list_filter = ("status", "tournament__organization", "tournament")
    search_fields = ("team__name", "tournament__name")
    autocomplete_fields = ("team", "tournament")
    inlines = (EntryPlayerInline,)
    list_select_related = ("team", "tournament")


@admin.register(EntryPlayer)
class EntryPlayerAdmin(admin.ModelAdmin):
    list_display = ("player", "entry", "tournament", "number", "status")
    list_filter = ("status", "tournament")
    search_fields = (
        "player__last_name",
        "player__first_name",
        "entry__team__name",
        "tournament__name",
    )
    autocomplete_fields = ("entry", "player", "tournament")
    list_select_related = ("player", "entry", "entry__team", "tournament")
