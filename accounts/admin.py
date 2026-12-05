from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, Tag, TagCategory, TagLimit


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # UserAdmin hashes passwords and shows a "change password" form,
    fieldsets = UserAdmin.fieldsets + (
        ("Profile", {"fields": ("name", "bio", "tags", "onboarding_progress")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Profile", {"fields": ("name", "email")}),
    )
    list_display = ["username", "name", "email", "is_staff"]
    filter_horizontal = ["groups", "user_permissions", "tags"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "category", "position"]
    list_filter = ["type", "category"]
    list_editable = ["position"]


@admin.register(TagCategory)
class TagCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "position"]
    list_editable = ["position"]


# "Tag limits": how many tags of each type a user can pick on "About you" (empty = no limit).
@admin.register(TagLimit)
class TagLimitAdmin(admin.ModelAdmin):
    list_display = ["type", "max_choices"]
