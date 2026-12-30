from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, Tag, TagCategory, TagLimit, ProfileAnswer

admin.site.register(ProfileAnswer)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # UserAdmin hashes passwords and shows a "change password" form,
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("name", "bio", "photo", "city", "tags", "onboarding_progress")}),
        *UserAdmin.fieldsets[2:],
    )
    add_fieldsets = (
        (None, {"fields": ("email", "name", "usable_password", "password1", "password2")}),
    )
    list_display = ["name", "email", "is_staff"]
    ordering = ["email"]
    search_fields = ["name", "email"]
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
