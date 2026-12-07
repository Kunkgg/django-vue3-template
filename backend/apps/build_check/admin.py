from django.contrib import admin

from .models import Group, Issue, Project, Summary, WhiteListRule


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("id", "group_name", "search_version", "c_version")
    search_fields = ("group_name", "search_version", "c_version")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("id", "project_name", "branch_name", "group")
    list_filter = ("group",)
    search_fields = ("project_name", "branch_name")


@admin.register(WhiteListRule)
class WhiteListRuleAdmin(admin.ModelAdmin):
    list_display = ("id", "rule_id", "rule_name", "create_at", "update_at")
    search_fields = ("rule_id", "rule_name", "description", "remark")


@admin.register(Summary)
class SummaryAdmin(admin.ModelAdmin):
    list_display = ("id", "project", "start_time", "url")
    list_filter = ("project",)


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ("id", "summary", "rule_name", "file_path")
    search_fields = ("rule_name", "file_path")
