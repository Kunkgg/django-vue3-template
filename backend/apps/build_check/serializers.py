from rest_framework import serializers

from .models import Group, Issue, Project, Summary, WhiteListRule


class GroupSerializer(serializers.ModelSerializer):
    project_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Group
        fields = (
            "id",
            "group_name",
            "search_version",
            "c_version",
            "project_count",
        )
        read_only_fields = ("id", "project_count")


class GroupBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ("id", "group_name", "search_version", "c_version")


class WhiteListRuleBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhiteListRule
        fields = ("id", "rule_id", "rule_name")


class WhiteListRuleSerializer(serializers.ModelSerializer):
    project_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = WhiteListRule
        fields = (
            "id",
            "rule_id",
            "rule_name",
            "description",
            "remark",
            "create_at",
            "update_at",
            "project_count",
        )
        read_only_fields = ("id", "create_at", "update_at", "project_count")


class ProjectSerializer(serializers.ModelSerializer):
    group_detail = GroupBriefSerializer(source="group", read_only=True)
    white_list_rule_ids = serializers.PrimaryKeyRelatedField(
        source="white_list_rules",
        queryset=WhiteListRule.objects.all(),
        many=True,
        required=False,
    )
    white_list_rule_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = (
            "id",
            "group",
            "group_detail",
            "project_name",
            "branch_name",
            "white_list_rule_ids",
            "white_list_rule_count",
        )
        read_only_fields = ("id", "group_detail", "white_list_rule_count")

    def get_white_list_rule_count(self, obj) -> int:
        annotated = getattr(obj, "white_list_rule_count", None)
        if annotated is not None:
            return annotated
        return obj.white_list_rules.count()


class BatchBindRulesSerializer(serializers.Serializer):
    MODE_CHOICES = (
        ("add", "追加绑定"),
        ("remove", "批量解绑"),
        ("replace", "全量覆盖"),
    )

    project_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
    rule_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
    )
    mode = serializers.ChoiceField(choices=MODE_CHOICES, default="add")

    def validate(self, attrs):
        if attrs["mode"] in ("add", "remove") and not attrs["rule_ids"]:
            raise serializers.ValidationError(
                {"rule_ids": ["追加或解绑模式下至少选择一条白名单规则。"]}
            )
        return attrs


class BatchBindProjectsSerializer(serializers.Serializer):
    MODE_CHOICES = (
        ("add", "追加绑定"),
        ("remove", "批量解绑"),
    )

    rule_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
    project_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
    mode = serializers.ChoiceField(choices=MODE_CHOICES, default="add")


class SummaryItemSerializer(serializers.ModelSerializer):
    total_issue_count = serializers.IntegerField(read_only=True, default=0)
    filtered_issue_count = serializers.IntegerField(read_only=True, default=0)
    active_issue_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Summary
        fields = (
            "id",
            "project",
            "start_time",
            "url",
            "active_issue_count",
            "filtered_issue_count",
            "total_issue_count",
        )


class IssueDetailSerializer(serializers.ModelSerializer):
    is_whitelisted = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Issue
        fields = (
            "id",
            "summary",
            "file_path",
            "src",
            "rule_name",
            "is_whitelisted",
        )


class ProjectAlertOverviewSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    project_name = serializers.CharField()
    branch_name = serializers.CharField()
    group = serializers.IntegerField()
    group_detail = GroupBriefSerializer()
    latest_summary = SummaryItemSerializer(allow_null=True)
    active_issue_count = serializers.IntegerField(allow_null=True)
    filtered_issue_count = serializers.IntegerField(allow_null=True)
    total_issue_count = serializers.IntegerField(allow_null=True)
