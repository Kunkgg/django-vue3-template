from typing import TYPE_CHECKING

from django.db import models


class SummaryGroup(models.Model):
    if TYPE_CHECKING:
        project_count: int

    id = models.AutoField(primary_key=True)
    group_name = models.CharField("组件名", max_length=128, unique=True)

    class Meta:
        db_table = "tbl_summary_group"
        verbose_name = "组件汇总分组"
        verbose_name_plural = "组件汇总分组"
        ordering = ["group_name", "id"]

    def __str__(self):
        return self.group_name


class CodeQualityProjectInfo(models.Model):
    DATA_TYPE_FULL = "全量源码级"
    DATA_TYPE_VERSION = "版本级"
    DATA_TYPE_CHOICES = (
        (DATA_TYPE_FULL, "全量源码级"),
        (DATA_TYPE_VERSION, "版本级"),
    )

    CODE_LEVEL_CHOICES = (
        (1, "1"),
        (2, "2"),
    )

    id = models.AutoField(primary_key=True)
    search_version = models.CharField("版本", max_length=64, db_index=True)
    group_name = models.CharField("组件名", max_length=128, db_index=True)
    group_id = models.IntegerField("组件ID", null=True, blank=True, db_index=True)
    c_version = models.CharField("C版本号", max_length=128, db_index=True)
    domain = models.CharField("子Domain", max_length=128, blank=True, default="Default")
    domain_id = models.CharField("Domain ID", max_length=128, blank=True, default="")
    data_type = models.CharField(
        "工程级别",
        max_length=32,
        choices=DATA_TYPE_CHOICES,
        default=DATA_TYPE_VERSION,
        db_index=True,
    )
    project_name = models.CharField("工程名", max_length=255, db_index=True)
    project_real_name = models.CharField("真实工程名", max_length=255, blank=True, default="")
    source_type = models.CharField("代码类型", max_length=64, blank=True, default="", db_index=True)
    lan = models.CharField("语言", max_length=64, blank=True, default="", db_index=True)
    sub_group = models.CharField("子模块", max_length=500, blank=True, default="")
    code_level = models.SmallIntegerField(
        "代码级别",
        choices=CODE_LEVEL_CHOICES,
        default=1,
        db_index=True,
    )
    whitebox_rule_set_id = models.CharField(
        "基线规则集名称",
        max_length=128,
        blank=True,
        default="",
        db_index=True,
    )
    support_tools = models.CharField("支持工具", max_length=500, blank=True, default="")

    class Meta:
        db_table = "tbl_code_quality_project_info"
        verbose_name = "Code Quality 工程配置"
        verbose_name_plural = "Code Quality 工程配置"
        ordering = ["id"]
        indexes = [
            models.Index(
                fields=["search_version", "whitebox_rule_set_id"],
                name="idx_cq_proj_ver_ruleset",
            ),
            models.Index(
                fields=["search_version", "group_name"],
                name="idx_cq_proj_ver_group",
            ),
            models.Index(
                fields=["search_version", "c_version"],
                name="idx_cq_proj_ver_cver",
            ),
            models.Index(
                fields=["search_version", "project_name"],
                name="idx_cq_proj_ver_pname",
            ),
        ]

    def __str__(self):
        return f"[{self.search_version}] {self.project_name}"


class RuleBase(models.Model):
    TYPE_NEW = "new"
    TYPE_CHOICES = (
        ("", "常规"),
        (TYPE_NEW, "新增规则"),
    )

    auto_id = models.AutoField(primary_key=True)
    search_version = models.CharField("版本", max_length=64, db_index=True)
    whitebox_rule_set_id = models.CharField("基线规则集名称", max_length=128, db_index=True)
    rule_name = models.CharField("规则名称", max_length=255, db_index=True)
    sub_rule_name = models.CharField("子规则名", max_length=255, blank=True, default="")
    rule_id = models.CharField("规则ID", max_length=128, db_index=True)
    type = models.CharField(
        "规则类型",
        max_length=32,
        choices=TYPE_CHOICES,
        blank=True,
        default="",
        db_index=True,
    )
    new_rule_expire = models.DateTimeField("新规则超期时间", null=True, blank=True, db_index=True)

    class Meta:
        db_table = "tbl_rule_base"
        verbose_name = "基线规则"
        verbose_name_plural = "基线规则"
        ordering = ["auto_id"]
        indexes = [
            models.Index(
                fields=["search_version", "whitebox_rule_set_id"],
                name="idx_rb_ver_ruleset",
            ),
            models.Index(
                fields=["search_version", "whitebox_rule_set_id", "rule_id"],
                name="idx_rb_ver_ruleset_rid",
            ),
            models.Index(
                fields=["type", "new_rule_expire"],
                name="idx_rb_type_expire",
            ),
        ]

    def __str__(self):
        return f"[{self.search_version}/{self.whitebox_rule_set_id}] {self.rule_id}"
