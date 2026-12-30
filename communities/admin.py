from django.contrib import admin
from .models import Community, CommunityMember


class CommunityMemberInline(admin.TabularInline):
    model = CommunityMember
    extra = 0


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ["name", "created_by", "created_at"]
    search_fields = ["name"]
    inlines = [CommunityMemberInline]
