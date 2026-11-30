from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, Tag


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # UserAdmin hashes passwords and shows a "change password" form,
    # instead of saving whatever is typed as plain text.
    fieldsets = UserAdmin.fieldsets + (
        ("Profile", {"fields": ("name", "bio", "tags", "onboarding_progress")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Profile", {"fields": ("name", "email")}),
    )
    list_display = ["username", "name", "email", "is_staff"]
    filter_horizontal = ["groups", "user_permissions", "tags"]


admin.site.register(Tag)
