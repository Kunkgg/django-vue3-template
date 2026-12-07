from django.apps import AppConfig


class BuildCheckConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.build_check"
    verbose_name = "构建规范检查"
