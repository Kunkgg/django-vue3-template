from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "nickname", "email", "bio", "is_staff", "date_joined")
        read_only_fields = ("id", "username", "is_staff", "date_joined")
