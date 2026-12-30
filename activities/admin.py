from django.contrib import admin
from .models import Activity, ActivityParticipant


class ActivityParticipantInline(admin.TabularInline):
    model = ActivityParticipant
    extra = 0


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ["title", "host", "community", "starts_at", "capacity", "join_mode", "status"]
    list_filter = ["status", "join_mode"]
    search_fields = ["title", "description", "area"]
    inlines = [ActivityParticipantInline]


@admin.register(ActivityParticipant)
class ActivityParticipantAdmin(admin.ModelAdmin):
    list_display = ["activity", "user", "status", "requested_at"]
    list_filter = ["status"]
