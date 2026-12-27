from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = (
        *(BaseUserAdmin.fieldsets or ()),
        ("扩展信息", {"fields": ("nickname", "bio")}),
    )
    list_display = ("username", "nickname", "email", "is_staff", "is_active")
