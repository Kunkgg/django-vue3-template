from django.contrib import admin

from .models import CodeQualityProjectInfo, RuleBase, SummaryGroup


@admin.register(SummaryGroup)
class SummaryGroupAdmin(admin.ModelAdmin):
    list_display = ("id", "group_name")
    search_fields = ("group_name",)


@admin.register(CodeQualityProjectInfo)
class CodeQualityProjectInfoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "search_version",
        "group_name",
        "c_version",
        "project_name",
        "data_type",
        "lan",
        "code_level",
        "whitebox_rule_set_id",
    )
    list_filter = ("search_version", "data_type", "lan", "code_level", "source_type")
    search_fields = ("project_name", "project_real_name", "group_name", "whitebox_rule_set_id")


@admin.register(RuleBase)
class RuleBaseAdmin(admin.ModelAdmin):
    list_display = (
        "auto_id",
        "search_version",
        "whitebox_rule_set_id",
        "rule_id",
        "rule_name",
        "sub_rule_name",
        "type",
        "new_rule_expire",
    )
    list_filter = ("search_version", "type")
    search_fields = ("whitebox_rule_set_id", "rule_id", "rule_name", "sub_rule_name")
