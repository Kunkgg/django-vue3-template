from django.contrib import admin

from .models import Note


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "tag", "is_pinned", "author", "updated_at")
    list_filter = ("tag", "is_pinned")
    search_fields = ("title", "content")
