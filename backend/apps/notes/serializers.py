from rest_framework import serializers

from .models import Note


class NoteSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Note
        fields = (
            "id",
            "title",
            "content",
            "tag",
            "is_pinned",
            "author",
            "author_name",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "author", "author_name", "created_at", "updated_at")
