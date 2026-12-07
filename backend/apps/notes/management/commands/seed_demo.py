from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.notes.models import Note

User = get_user_model()

DEMO_NOTES = [
    {
        "title": "欢迎使用 Django + Vue3 原型模板",
        "content": (
            "这是一个已打通 JWT 鉴权、DRF 接口与 Element Plus 表单的示例模块，"
            "可直接在此基础上扩展。"
        ),
        "tag": "guide",
        "is_pinned": True,
    },
    {
        "title": "插件试用记录：drf-spectacular",
        "content": "访问 /api/docs/ 即可打开自动生成的 Swagger UI 文档，方便调试新加的后端接口。",
        "tag": "plugin",
        "is_pinned": False,
    },
    {
        "title": "前端 Playground 使用提示",
        "content": (
            "切换到左侧 Playground 菜单，"
            "即可在空白页面中直接测试 Element Plus 组件或新的前端库。"
        ),
        "tag": "prototype",
        "is_pinned": False,
    },
]


class Command(BaseCommand):
    help = "Idempotently seed demo admin user (admin/admin123) and sample notes."

    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@example.com",
                "nickname": "管理员",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            user.set_password("admin123")
            user.save()
            self.stdout.write(self.style.SUCCESS("Created demo superuser: admin / admin123"))
        else:
            self.stdout.write("Demo user 'admin' already exists.")

        created_notes = 0
        for item in DEMO_NOTES:
            _, note_created = Note.objects.get_or_create(
                author=user,
                title=item["title"],
                defaults={
                    "content": item["content"],
                    "tag": item["tag"],
                    "is_pinned": item["is_pinned"],
                },
            )
            if note_created:
                created_notes += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_notes} new demo notes created "
                f"(total for admin: {Note.objects.filter(author=user).count()})."
            )
        )
