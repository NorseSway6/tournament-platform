from django.contrib import admin

from apps.schedule.models import MatchOfficial, Venue


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "address")
    list_filter = ("organization",)
    search_fields = ("name", "address", "organization__name")
    autocomplete_fields = ("organization",)


@admin.register(MatchOfficial)
class MatchOfficialAdmin(admin.ModelAdmin):
    list_display = ("match", "official", "role")
    list_filter = ("role", "match__tournament")
    search_fields = ("official__username", "official__display_name", "match__id")
    autocomplete_fields = ("match", "official")
