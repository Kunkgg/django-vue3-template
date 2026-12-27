from typing import Any

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Note

User = get_user_model()


class TemplateApiTests(APITestCase):
    client: Any

    def setUp(self):
        self.username = "tester"
        self.password = "testpass123"
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password,
            nickname="测试用户",
        )

    def _authenticate(self):
        resp = self.client.post(
            reverse("token-obtain-pair"),
            {"username": self.username, "password": self.password},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        token = resp.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return resp.data

    def test_health_check_is_public(self):
        resp = self.client.get(reverse("health-check"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "ok")

    def test_jwt_login_refresh_and_me(self):
        tokens = self._authenticate()

        me_resp = self.client.get(reverse("auth-me"))
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data["username"], self.username)
        self.assertEqual(me_resp.data["nickname"], "测试用户")

        refresh_resp = self.client.post(
            reverse("token-refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_resp.data)

    def test_notes_require_authentication(self):
        resp = self.client.get(reverse("note-list"))
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_notes_crud_and_search(self):
        self._authenticate()

        # Create
        create_resp = self.client.post(
            reverse("note-list"),
            {"title": "DRF 实验", "content": "测试新建笔记", "tag": "plugin", "is_pinned": True},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        note_id = create_resp.data["id"]
        self.assertEqual(Note.objects.count(), 1)

        # List & search
        list_resp = self.client.get(reverse("note-list"), {"search": "DRF", "tag": "plugin"})
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 1)

        # Update
        update_resp = self.client.patch(
            reverse("note-detail", args=[note_id]),
            {"title": "DRF 实验（已更新）", "is_pinned": False},
            format="json",
        )
        self.assertEqual(update_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(update_resp.data["title"], "DRF 实验（已更新）")

        # Delete
        delete_resp = self.client.delete(reverse("note-detail", args=[note_id]))
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Note.objects.count(), 0)
