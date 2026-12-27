from rest_framework import serializers

from .models import CodeQualityProjectInfo, RuleBase, SummaryGroup
from .services import (
    PROJECT_REPLACEABLE_FIELDS,
    RULE_REPLACEABLE_FIELDS,
    normalize_csv_tokens,
)


class SummaryGroupSerializer(serializers.ModelSerializer):
    project_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = SummaryGroup
        fields = ("id", "group_name", "project_count")
        read_only_fields = ("id", "project_count")


class CodeQualityProjectInfoSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")
    rule_set_valid = serializers.SerializerMethodField()
    rule_set_rule_count = serializers.SerializerMethodField()

    class Meta:
        model = CodeQualityProjectInfo
        fields = (
            "id",
            "search_version",
            "group_name",
            "group_id",
            "c_version",
            "domain",
            "domain_id",
            "data_type",
            "project_name",
            "project_real_name",
            "source_type",
            "lan",
            "sub_group",
            "code_level",
            "whitebox_rule_set_id",
            "support_tools",
            "rule_set_valid",
            "rule_set_rule_count",
        )
        read_only_fields = ("id", "rule_set_valid", "rule_set_rule_count")

    def _get_rule_set_count(self, obj: CodeQualityProjectInfo) -> int | None:
        if not obj.whitebox_rule_set_id:
            return None
        rule_set_map: dict[tuple[str, str], int] | None = self.context.get("rule_set_map")
        if rule_set_map is not None:
            return rule_set_map.get((obj.search_version, obj.whitebox_rule_set_id), 0)
        return RuleBase.objects.filter(
            search_version=obj.search_version,
            whitebox_rule_set_id=obj.whitebox_rule_set_id,
        ).count()

    def get_rule_set_valid(self, obj: CodeQualityProjectInfo) -> bool | None:
        count = self._get_rule_set_count(obj)
        if count is None:
            return None
        return count > 0

    def get_rule_set_rule_count(self, obj: CodeQualityProjectInfo) -> int:
        count = self._get_rule_set_count(obj)
        return count or 0

    def validate(self, attrs):
        if "sub_group" in attrs:
            attrs["sub_group"] = normalize_csv_tokens(attrs["sub_group"])
        if "support_tools" in attrs:
            attrs["support_tools"] = normalize_csv_tokens(attrs["support_tools"])

        group_id = attrs.get("group_id")
        group_name = attrs.get("group_name")
        if group_id is not None and not group_name:
            group = SummaryGroup.objects.filter(id=group_id).first()
            if group:
                attrs["group_name"] = group.group_name
        elif group_name and group_id is None:
            group = SummaryGroup.objects.filter(group_name=group_name).first()
            if group:
                attrs["group_id"] = group.id
        return attrs


class RuleBaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = RuleBase
        fields = (
            "auto_id",
            "search_version",
            "whitebox_rule_set_id",
            "rule_name",
            "sub_rule_name",
            "rule_id",
            "type",
            "new_rule_expire",
        )
        read_only_fields = ("auto_id",)

    def validate(self, attrs):
        rule_type = attrs.get("type", getattr(self.instance, "type", ""))
        if rule_type not in ("", RuleBase.TYPE_NEW):
            raise serializers.ValidationError({"type": ["type 仅允许为空或 new。"]})
        if rule_type == "" and "type" in attrs and "new_rule_expire" not in attrs:
            attrs["new_rule_expire"] = None
        return attrs


class ReplacementRuleSerializer(serializers.Serializer):
    field = serializers.CharField()
    find = serializers.CharField(allow_blank=False)
    replace = serializers.CharField(allow_blank=True, default="")


class ProjectBatchUpdateSerializer(serializers.Serializer):
    SCOPE_CHOICES = (("ids", "勾选行"), ("filter", "按筛选条件"))
    TOKEN_MODE_CHOICES = (("replace", "覆盖"), ("add", "追加"), ("remove", "移除"))

    scope = serializers.ChoiceField(choices=SCOPE_CHOICES, default="ids")
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)
    dry_run = serializers.BooleanField(default=False)

    whitebox_rule_set_id = serializers.CharField(required=False, allow_blank=True)
    code_level = serializers.ChoiceField(
        choices=CodeQualityProjectInfo.CODE_LEVEL_CHOICES,
        required=False,
    )
    data_type = serializers.ChoiceField(
        choices=CodeQualityProjectInfo.DATA_TYPE_CHOICES,
        required=False,
    )
    source_type = serializers.CharField(required=False, allow_blank=True)
    lan = serializers.CharField(required=False, allow_blank=True)
    domain = serializers.CharField(required=False, allow_blank=True)
    group_id = serializers.IntegerField(required=False, allow_null=True)
    group_name = serializers.CharField(required=False, allow_blank=True)
    sub_group = serializers.CharField(required=False, allow_blank=True)
    sub_group_mode = serializers.ChoiceField(choices=TOKEN_MODE_CHOICES, default="replace")
    support_tools = serializers.CharField(required=False, allow_blank=True)
    support_tools_mode = serializers.ChoiceField(choices=TOKEN_MODE_CHOICES, default="replace")

    def validate(self, attrs):
        if attrs["scope"] == "ids" and not attrs.get("ids"):
            raise serializers.ValidationError({"ids": ["勾选模式下至少选择一条工程记录。"]})
        updatable = {
            "whitebox_rule_set_id",
            "code_level",
            "data_type",
            "source_type",
            "lan",
            "domain",
            "group_id",
            "group_name",
            "sub_group",
            "support_tools",
        }
        if not any(field in attrs for field in updatable):
            raise serializers.ValidationError("至少需要指定一个待修改字段。")
        return attrs


class ProjectBatchReplaceSerializer(serializers.Serializer):
    SCOPE_CHOICES = (("ids", "勾选行"), ("filter", "按筛选条件"))

    scope = serializers.ChoiceField(choices=SCOPE_CHOICES, default="filter")
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)
    replacements = ReplacementRuleSerializer(many=True, allow_empty=False)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["scope"] == "ids" and not attrs.get("ids"):
            raise serializers.ValidationError({"ids": ["勾选模式下至少选择一条工程记录。"]})
        for rule in attrs["replacements"]:
            if rule["field"] not in PROJECT_REPLACEABLE_FIELDS:
                raise serializers.ValidationError(
                    {"replacements": [f"不支持批量替换字段: {rule['field']}"]}
                )
        return attrs


class BatchDeleteSerializer(serializers.Serializer):
    SCOPE_CHOICES = (("ids", "勾选行"), ("filter", "按筛选条件"))

    scope = serializers.ChoiceField(choices=SCOPE_CHOICES, default="ids")
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["scope"] == "ids" and not attrs.get("ids"):
            raise serializers.ValidationError({"ids": ["勾选模式下至少选择一条记录。"]})
        return attrs


class ProjectCloneVersionSerializer(serializers.Serializer):
    source_search_version = serializers.CharField(allow_blank=False)
    target_search_version = serializers.CharField(allow_blank=False)
    filters = serializers.DictField(required=False, default=dict)
    replacements = ReplacementRuleSerializer(many=True, required=False, default=list)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        for rule in attrs.get("replacements", []):
            if rule["field"] not in PROJECT_REPLACEABLE_FIELDS or rule["field"] == "search_version":
                raise serializers.ValidationError(
                    {"replacements": [f"克隆不支持替换字段: {rule['field']}"]}
                )
        return attrs


class RuleBatchUpdateSerializer(serializers.Serializer):
    SCOPE_CHOICES = (("ids", "勾选行"), ("filter", "按筛选条件"))
    ACTION_CHOICES = (
        ("set_new", "标记为新规则"),
        ("extend_expire", "延期超期时间"),
        ("clear_new", "清除新规则标志"),
        ("set_rule_set", "修改所属规则集"),
    )

    scope = serializers.ChoiceField(choices=SCOPE_CHOICES, default="ids")
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)
    action = serializers.ChoiceField(choices=ACTION_CHOICES)
    new_rule_expire = serializers.DateTimeField(required=False, allow_null=True)
    extend_days = serializers.IntegerField(min_value=1, max_value=3650, required=False)
    whitebox_rule_set_id = serializers.CharField(required=False, allow_blank=False)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["scope"] == "ids" and not attrs.get("ids"):
            raise serializers.ValidationError({"ids": ["勾选模式下至少选择一条规则记录。"]})
        act = attrs["action"]
        if (
            act == "extend_expire"
            and not attrs.get("extend_days")
            and not attrs.get("new_rule_expire")
        ):
            raise serializers.ValidationError("延期操作需要提供 extend_days 或 new_rule_expire。")
        if act == "set_rule_set" and not attrs.get("whitebox_rule_set_id"):
            raise serializers.ValidationError({"whitebox_rule_set_id": ["请填写目标规则集名称。"]})
        return attrs


class RuleBatchReplaceSerializer(serializers.Serializer):
    SCOPE_CHOICES = (("ids", "勾选行"), ("filter", "按筛选条件"))

    scope = serializers.ChoiceField(choices=SCOPE_CHOICES, default="filter")
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    filters = serializers.DictField(required=False, default=dict)
    replacements = ReplacementRuleSerializer(many=True, allow_empty=False)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["scope"] == "ids" and not attrs.get("ids"):
            raise serializers.ValidationError({"ids": ["勾选模式下至少选择一条规则记录。"]})
        for rule in attrs["replacements"]:
            if rule["field"] not in RULE_REPLACEABLE_FIELDS:
                raise serializers.ValidationError(
                    {"replacements": [f"不支持批量替换字段: {rule['field']}"]}
                )
        return attrs


class RuleCloneSerializer(serializers.Serializer):
    source_search_version = serializers.CharField(allow_blank=False)
    target_search_version = serializers.CharField(allow_blank=False)
    source_rule_set_id = serializers.CharField(required=False, allow_blank=True, default="")
    target_rule_set_id = serializers.CharField(required=False, allow_blank=True, default="")
    replacements = ReplacementRuleSerializer(many=True, required=False, default=list)
    keep_new_flag = serializers.BooleanField(default=True)
    new_rule_expire_override = serializers.DateTimeField(required=False, allow_null=True)
    dry_run = serializers.BooleanField(default=False)

    def validate(self, attrs):
        for rule in attrs.get("replacements", []):
            if rule["field"] not in RULE_REPLACEABLE_FIELDS or rule["field"] == "search_version":
                raise serializers.ValidationError(
                    {"replacements": [f"克隆不支持替换字段: {rule['field']}"]}
                )
        return attrs


class CleanupExpiredSerializer(serializers.Serializer):
    search_version = serializers.CharField(required=False, allow_blank=True, default="")
    dry_run = serializers.BooleanField(default=False)
