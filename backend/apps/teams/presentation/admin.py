from django.contrib import admin

from apps.registrations.models import TournamentEntry
from apps.teams.infrastructure.db.models import Player, Team


class TeamEntryInline(admin.TabularInline):
    model = TournamentEntry
    extra = 0
    fields = ("tournament", "status")
    show_change_link = True


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "captain", "city", "created_at")
    list_filter = ("city",)
    search_fields = ("name", "city", "captain__username", "captain__display_name")
    autocomplete_fields = ("captain",)
    readonly_fields = ("created_at", "updated_at")
    inlines = (TeamEntryInline,)


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("last_name", "first_name", "middle_name", "birth_date", "user", "created_by")
    search_fields = (
        "last_name",
        "first_name",
        "middle_name",
        "user__username",
        "user__phone",
        "created_by__username",
    )
    autocomplete_fields = ("user", "created_by")
    list_select_related = ("user", "created_by")
