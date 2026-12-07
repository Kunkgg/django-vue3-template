from django.db.models import Q
from rest_framework import viewsets

from .models import Note
from .serializers import NoteSerializer


class NoteViewSet(viewsets.ModelViewSet):
    serializer_class = NoteSerializer

    def get_queryset(self):
        qs = Note.objects.select_related("author").filter(author=self.request.user)
        search = self.request.query_params.get("search", "").strip()
        tag = self.request.query_params.get("tag", "").strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(content__icontains=search))
        if tag:
            qs = qs.filter(tag=tag)
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)
