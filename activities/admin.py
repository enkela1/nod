from django.contrib import admin
from .models import Activity, ActivityParticipant, ActivityRating

admin.site.register(ActivityRating)


class ActivityParticipantInline(admin.TabularInline):
    model = ActivityParticipant
    extra = 0


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ["title", "host_names", "community", "starts_at", "capacity", "join_mode", "status"]
    list_filter = ["status", "join_mode"]
    search_fields = ["title", "description", "area"]
    inlines = [ActivityParticipantInline]

    def save_formset(self, request, form, formset, change):
        activity = form.instance
        if not change and activity.created_by_id and formset.model is ActivityParticipant:
            # Activity.save() already inserted the creator as an accepted host.
            for inline in formset.extra_forms:
                if inline.instance.user_id == activity.created_by_id:
                    host = activity.hosts().get(user_id=activity.created_by_id)
                    host.note = inline.instance.note
                    host.responded_at = inline.instance.responded_at or host.responded_at
                    inline.instance = host
        super().save_formset(request, form, formset, change)


@admin.register(ActivityParticipant)
class ActivityParticipantAdmin(admin.ModelAdmin):
    list_display = ["activity", "user", "role", "status", "requested_at"]
    list_filter = ["status"]
