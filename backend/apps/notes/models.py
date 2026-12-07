from django.conf import settings
from django.db import models


class Note(models.Model):
    title = models.CharField("标题", max_length=120)
    content = models.TextField("内容", blank=True, default="")
    tag = models.CharField("标签", max_length=32, blank=True, default="prototype")
    is_pinned = models.BooleanField("置顶", default=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notes",
        verbose_name="作者",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "实验笔记"
        verbose_name_plural = "实验笔记"
        ordering = ["-is_pinned", "-updated_at"]

    def __str__(self):
        return self.title
