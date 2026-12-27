from typing import TYPE_CHECKING

from django.db import models


class Group(models.Model):
    group_name = models.CharField("组件名", max_length=128)
    search_version = models.CharField("大版本号", max_length=64)
    c_version = models.CharField("C版本标识", max_length=64)

    class Meta:
        verbose_name = "组件分组"
        verbose_name_plural = "组件分组"
        ordering = ["group_name", "search_version", "c_version", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["group_name", "search_version", "c_version"],
                name="uniq_group_name_versions",
            )
        ]

    def __str__(self):
        return f"{self.group_name} ({self.search_version} / {self.c_version})"


class WhiteListRule(models.Model):
    rule_id = models.CharField("规则ID", max_length=64, unique=True)
    rule_name = models.CharField("规则名称", max_length=200)
    description = models.TextField("规则描述", blank=True, default="")
    remark = models.TextField("备注", blank=True, default="")
    create_at = models.DateTimeField("创建时间", auto_now_add=True)
    update_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "白名单规则"
        verbose_name_plural = "白名单规则"
        ordering = ["-update_at", "-id"]

    def __str__(self):
        return f"{self.rule_id} - {self.rule_name}"


class Project(models.Model):
    group = models.ForeignKey(
        Group,
        on_delete=models.PROTECT,
        related_name="projects",
        verbose_name="所属组件分组",
    )
    project_name = models.CharField("工程名称", max_length=128)
    branch_name = models.CharField("分支名称", max_length=128)
    white_list_rules = models.ManyToManyField(
        WhiteListRule,
        related_name="projects",
        blank=True,
        verbose_name="白名单规则",
    )

    class Meta:
        verbose_name = "CodeCheck 工程"
        verbose_name_plural = "CodeCheck 工程"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["project_name", "branch_name"],
                name="uniq_project_branch",
            )
        ]

    def __str__(self):
        return f"{self.project_name}@{self.branch_name}"


class Summary(models.Model):
    if TYPE_CHECKING:
        total_issue_count: int
        filtered_issue_count: int
        active_issue_count: int

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="summaries",
        verbose_name="所属工程",
    )
    start_time = models.DateTimeField("扫描开始时间")
    url = models.URLField("扫描报告链接", max_length=500, blank=True, default="")

    class Meta:
        verbose_name = "扫描摘要"
        verbose_name_plural = "扫描摘要"
        ordering = ["-start_time", "-id"]

    def __str__(self):
        return f"{self.project} @ {self.start_time}"


class Issue(models.Model):
    summary = models.ForeignKey(
        Summary,
        on_delete=models.CASCADE,
        related_name="issues",
        verbose_name="所属扫描摘要",
    )
    file_path = models.CharField("文件路径", max_length=500)
    src = models.TextField("源码片段", blank=True, default="")
    rule_name = models.CharField("触发规则名", max_length=200)

    class Meta:
        verbose_name = "告警详情"
        verbose_name_plural = "告警详情"
        ordering = ["id"]

    def __str__(self):
        return f"[{self.rule_name}] {self.file_path}"
