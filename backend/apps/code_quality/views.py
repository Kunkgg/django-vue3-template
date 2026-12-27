from collections.abc import Mapping
from datetime import timedelta
from typing import Any, cast

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, QuerySet
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from .models import CodeQualityProjectInfo, RuleBase, SummaryGroup
from .pagination import CodeQualityPagination
from .serializers import (
    BatchDeleteSerializer,
    CleanupExpiredSerializer,
    CodeQualityProjectInfoSerializer,
    ProjectBatchReplaceSerializer,
    ProjectBatchUpdateSerializer,
    ProjectCloneVersionSerializer,
    RuleBaseSerializer,
    RuleBatchReplaceSerializer,
    RuleBatchUpdateSerializer,
    RuleCloneSerializer,
    SummaryGroupSerializer,
)
from .services import (
    BULK_BATCH_SIZE,
    PROJECT_CSV_FIELDS,
    PROJECT_REPLACEABLE_FIELDS,
    RULE_CSV_FIELDS,
    RULE_REPLACEABLE_FIELDS,
    apply_csv_token_update,
    batch_replace_queryset,
    build_csv_template,
    cleanup_expired_new_rules,
    clone_projects_to_version,
    clone_rules_to_version,
    export_csv_content,
    extend_rule_expire,
    get_valid_rule_set_map,
    import_projects_from_csv,
    import_rules_from_csv,
    split_csv_tokens,
)


def _param_str(params: Mapping[str, Any], key: str) -> str:
    value = params.get(key)
    if value is None:
        return ""
    return str(value).strip()


def filter_projects_queryset(
    qs: QuerySet[CodeQualityProjectInfo],
    params: Mapping[str, Any],
) -> QuerySet[CodeQualityProjectInfo]:
    search = _param_str(params, "search")
    search_version = _param_str(params, "search_version")
    group_name = _param_str(params, "group_name")
    group_id = _param_str(params, "group_id")
    c_version = _param_str(params, "c_version")
    domain = _param_str(params, "domain")
    data_type = _param_str(params, "data_type")
    source_type = _param_str(params, "source_type")
    lan = _param_str(params, "lan")
    code_level = _param_str(params, "code_level")
    whitebox_rule_set_id = _param_str(params, "whitebox_rule_set_id")
    sub_group = _param_str(params, "sub_group")
    support_tools = _param_str(params, "support_tools")
    rule_set_status = _param_str(params, "rule_set_status")

    if search:
        qs = qs.filter(
            Q(project_name__icontains=search)
            | Q(project_real_name__icontains=search)
            | Q(group_name__icontains=search)
            | Q(c_version__icontains=search)
            | Q(whitebox_rule_set_id__icontains=search)
            | Q(sub_group__icontains=search)
            | Q(support_tools__icontains=search)
        )
    if search_version:
        qs = qs.filter(search_version=search_version)
    if group_name:
        qs = qs.filter(group_name=group_name)
    if group_id:
        try:
            qs = qs.filter(group_id=int(group_id))
        except ValueError:
            qs = qs.none()
    if c_version:
        qs = qs.filter(c_version=c_version)
    if domain:
        qs = qs.filter(domain=domain)
    if data_type:
        qs = qs.filter(data_type=data_type)
    if source_type:
        qs = qs.filter(source_type=source_type)
    if lan:
        qs = qs.filter(lan=lan)
    if code_level:
        try:
            qs = qs.filter(code_level=int(code_level))
        except ValueError:
            qs = qs.none()
    if whitebox_rule_set_id:
        qs = qs.filter(whitebox_rule_set_id=whitebox_rule_set_id)
    if sub_group:
        qs = qs.filter(sub_group__icontains=sub_group)
    if support_tools:
        qs = qs.filter(support_tools__icontains=support_tools)

    if rule_set_status in ("valid", "missing", "unbound"):
        if rule_set_status == "unbound":
            qs = qs.filter(whitebox_rule_set_id="")
        else:
            rule_exists = RuleBase.objects.filter(
                search_version=OuterRef("search_version"),
                whitebox_rule_set_id=OuterRef("whitebox_rule_set_id"),
            )
            qs = qs.exclude(whitebox_rule_set_id="").annotate(_rule_exists=Exists(rule_exists))
            if rule_set_status == "valid":
                qs = qs.filter(_rule_exists=True)
            else:
                qs = qs.filter(_rule_exists=False)
    return qs


def filter_rules_queryset(
    qs: QuerySet[RuleBase],
    params: Mapping[str, Any],
) -> QuerySet[RuleBase]:
    search = _param_str(params, "search")
    search_version = _param_str(params, "search_version")
    whitebox_rule_set_id = _param_str(params, "whitebox_rule_set_id")
    rule_type = _param_str(params, "type")
    expire_status = _param_str(params, "expire_status")

    if search:
        qs = qs.filter(
            Q(rule_name__icontains=search)
            | Q(sub_rule_name__icontains=search)
            | Q(rule_id__icontains=search)
            | Q(whitebox_rule_set_id__icontains=search)
        )
    if search_version:
        qs = qs.filter(search_version=search_version)
    if whitebox_rule_set_id:
        qs = qs.filter(whitebox_rule_set_id=whitebox_rule_set_id)
    if rule_type == "new":
        qs = qs.filter(type=RuleBase.TYPE_NEW)
    elif rule_type == "normal":
        qs = qs.filter(type="")

    now = timezone.now()
    if expire_status == "active_new":
        qs = qs.filter(type=RuleBase.TYPE_NEW).filter(
            Q(new_rule_expire__isnull=True) | Q(new_rule_expire__gt=now)
        )
    elif expire_status == "expired_new":
        qs = qs.filter(
            type=RuleBase.TYPE_NEW,
            new_rule_expire__isnull=False,
            new_rule_expire__lte=now,
        )
    elif expire_status == "expiring_soon":
        qs = qs.filter(
            type=RuleBase.TYPE_NEW,
            new_rule_expire__gt=now,
            new_rule_expire__lte=now + timedelta(days=7),
        )
    return qs


class SummaryGroupViewSet(viewsets.ModelViewSet):
    serializer_class = SummaryGroupSerializer
    pagination_class = CodeQualityPagination

    def get_queryset(self):
        qs = SummaryGroup.objects.all().order_by("group_name", "id")
        request = cast(Request, self.request)
        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(group_name__icontains=search)
        return qs

    def _attach_project_counts(self, groups: list[SummaryGroup]) -> list[SummaryGroup]:
        if not groups:
            return groups
        ids = [g.id for g in groups]
        counts = dict(
            CodeQualityProjectInfo.objects.filter(group_id__in=ids)
            .values("group_id")
            .annotate(cnt=Count("id"))
            .values_list("group_id", "cnt")
        )
        for group in groups:
            group.project_count = counts.get(group.id, 0)
        return groups

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        if request.query_params.get("all", "").lower() in ("1", "true", "yes"):
            items = self._attach_project_counts(list(queryset))
            serializer = self.get_serializer(items, many=True)
            return Response(serializer.data)
        page = self.paginate_queryset(queryset)
        if page is not None:
            items = self._attach_project_counts(list(page))
            serializer = self.get_serializer(items, many=True)
            return self.get_paginated_response(serializer.data)
        items = self._attach_project_counts(list(queryset))
        serializer = self.get_serializer(items, many=True)
        return Response(serializer.data)


class CodeQualityProjectInfoViewSet(viewsets.ModelViewSet):
    serializer_class = CodeQualityProjectInfoSerializer
    pagination_class = CodeQualityPagination

    def get_queryset(self):
        request = cast(Request, self.request)
        return filter_projects_queryset(
            CodeQualityProjectInfo.objects.all().order_by("id"),
            request.query_params,
        )

    def _resolve_scope_queryset(self, scope: str, ids: list[int], filters: Mapping[str, Any]):
        if scope == "ids":
            return CodeQualityProjectInfo.objects.filter(id__in=ids).order_by("id")
        return filter_projects_queryset(
            CodeQualityProjectInfo.objects.all().order_by("id"),
            filters,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        items = list(page) if page is not None else list(queryset)
        versions = {item.search_version for item in items}
        rule_set_map = get_valid_rule_set_map(versions)
        serializer = self.get_serializer(
            items,
            many=True,
            context={**self.get_serializer_context(), "rule_set_map": rule_set_map},
        )
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="filter-options")
    def filter_options(self, request):
        search_version = request.query_params.get("search_version", "").strip()
        all_versions = list(
            dict.fromkeys(
                list(
                    CodeQualityProjectInfo.objects.order_by("search_version")
                    .values_list("search_version", flat=True)
                    .distinct()
                )
                + list(
                    RuleBase.objects.order_by("search_version")
                    .values_list("search_version", flat=True)
                    .distinct()
                )
            )
        )
        base_qs = CodeQualityProjectInfo.objects.all()
        if search_version:
            base_qs = base_qs.filter(search_version=search_version)

        filtered_qs = filter_projects_queryset(
            CodeQualityProjectInfo.objects.all(),
            request.query_params,
        )
        rule_exists = RuleBase.objects.filter(
            search_version=OuterRef("search_version"),
            whitebox_rule_set_id=OuterRef("whitebox_rule_set_id"),
        )
        total_count = filtered_qs.count()
        unbound_count = filtered_qs.filter(whitebox_rule_set_id="").count()
        missing_count = (
            filtered_qs.exclude(whitebox_rule_set_id="")
            .annotate(_rule_exists=Exists(rule_exists))
            .filter(_rule_exists=False)
            .count()
        )

        sub_group_tokens: set[str] = set()
        tool_tokens: set[str] = set()
        for sg, st in base_qs.values_list("sub_group", "support_tools").distinct():
            sub_group_tokens.update(split_csv_tokens(sg))
            tool_tokens.update(split_csv_tokens(st))

        rule_set_qs = RuleBase.objects.all()
        if search_version:
            rule_set_qs = rule_set_qs.filter(search_version=search_version)
        available_rule_sets = sorted(
            set(rule_set_qs.values_list("whitebox_rule_set_id", flat=True).distinct())
            | set(
                base_qs.exclude(whitebox_rule_set_id="")
                .values_list("whitebox_rule_set_id", flat=True)
                .distinct()
            )
        )

        return Response(
            {
                "search_versions": sorted(v for v in all_versions if v),
                "group_names": sorted(
                    v for v in base_qs.values_list("group_name", flat=True).distinct() if v
                ),
                "c_versions": sorted(
                    v for v in base_qs.values_list("c_version", flat=True).distinct() if v
                ),
                "source_types": sorted(
                    v for v in base_qs.values_list("source_type", flat=True).distinct() if v
                ),
                "lans": sorted(v for v in base_qs.values_list("lan", flat=True).distinct() if v),
                "whitebox_rule_set_ids": available_rule_sets,
                "defined_rule_set_ids": sorted(
                    v
                    for v in rule_set_qs.values_list("whitebox_rule_set_id", flat=True).distinct()
                    if v
                ),
                "sub_groups": sorted(sub_group_tokens),
                "support_tools": sorted(tool_tokens),
                "summary": {
                    "total_count": total_count,
                    "unbound_count": unbound_count,
                    "missing_rule_set_count": missing_count,
                },
            }
        )

    @action(detail=False, methods=["post"], url_path="batch-update")
    def batch_update(self, request):
        serializer = ProjectBatchUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        matched_count = qs.count()
        if data["dry_run"]:
            return Response({"matched_count": matched_count, "updated_count": 0})
        if matched_count == 0:
            return Response({"matched_count": 0, "updated_count": 0})

        direct_fields: dict[str, Any] = {}
        for field in (
            "whitebox_rule_set_id",
            "code_level",
            "data_type",
            "source_type",
            "lan",
            "domain",
        ):
            if field in data:
                direct_fields[field] = data[field]

        if "group_id" in data or "group_name" in data:
            gid = data.get("group_id")
            gname = data.get("group_name")
            if gid is not None and not gname:
                grp = SummaryGroup.objects.filter(id=gid).first()
                gname = grp.group_name if grp else ""
            elif gname and gid is None:
                grp = SummaryGroup.objects.filter(group_name=gname).first()
                gid = grp.id if grp else None
            direct_fields["group_id"] = gid
            if gname is not None:
                direct_fields["group_name"] = gname

        has_token_ops = ("sub_group" in data and data["sub_group_mode"] != "replace") or (
            "support_tools" in data and data["support_tools_mode"] != "replace"
        )
        if not has_token_ops:
            if "sub_group" in data:
                direct_fields["sub_group"] = apply_csv_token_update(
                    "", data["sub_group"], "replace"
                )
            if "support_tools" in data:
                direct_fields["support_tools"] = apply_csv_token_update(
                    "", data["support_tools"], "replace"
                )
            with transaction.atomic():
                updated_count = qs.update(**direct_fields)
            return Response({"matched_count": matched_count, "updated_count": updated_count})

        update_fields = list(direct_fields.keys())
        if "sub_group" in data:
            update_fields.append("sub_group")
        if "support_tools" in data:
            update_fields.append("support_tools")

        objects: list[CodeQualityProjectInfo] = []
        for obj in qs.iterator(chunk_size=BULK_BATCH_SIZE):
            for k, v in direct_fields.items():
                setattr(obj, k, v)
            if "sub_group" in data:
                obj.sub_group = apply_csv_token_update(
                    obj.sub_group, data["sub_group"], data["sub_group_mode"]
                )
            if "support_tools" in data:
                obj.support_tools = apply_csv_token_update(
                    obj.support_tools, data["support_tools"], data["support_tools_mode"]
                )
            objects.append(obj)

        with transaction.atomic():
            for idx in range(0, len(objects), BULK_BATCH_SIZE):
                CodeQualityProjectInfo.objects.bulk_update(
                    objects[idx : idx + BULK_BATCH_SIZE],
                    update_fields,
                    batch_size=BULK_BATCH_SIZE,
                )
        return Response({"matched_count": matched_count, "updated_count": len(objects)})

    @action(detail=False, methods=["post"], url_path="batch-replace")
    def batch_replace(self, request):
        serializer = ProjectBatchReplaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        result = batch_replace_queryset(
            queryset=qs,
            replacements=data["replacements"],
            allowed_fields=PROJECT_REPLACEABLE_FIELDS,
            pk_field="id",
            label_field="project_name",
            dry_run=data["dry_run"],
        )
        return Response(result)

    @action(detail=False, methods=["post"], url_path="batch-delete")
    def batch_delete(self, request):
        serializer = BatchDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        matched_count = qs.count()
        if data["dry_run"]:
            return Response({"matched_count": matched_count, "deleted_count": 0})
        deleted_count, _ = qs.delete()
        return Response({"matched_count": matched_count, "deleted_count": deleted_count})

    @action(detail=False, methods=["post"], url_path="clone-version")
    def clone_version(self, request):
        serializer = ProjectCloneVersionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        merged_filters = dict(data.get("filters", {}))
        merged_filters["search_version"] = data["source_search_version"]
        qs = filter_projects_queryset(
            CodeQualityProjectInfo.objects.all().order_by("id"),
            merged_filters,
        )
        result = clone_projects_to_version(
            queryset=qs,
            target_search_version=data["target_search_version"],
            replacements=data.get("replacements", []),
            dry_run=data["dry_run"],
        )
        return Response(result)

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        qs = self.filter_queryset(self.get_queryset())
        content = export_csv_content(qs, PROJECT_CSV_FIELDS)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="code_quality_projects.csv"'
        return response

    @action(detail=False, methods=["get"], url_path="import-template")
    def import_template(self, request):
        sample = [
            "27B",
            "HERT BBU",
            "1",
            "HERT BBU 52C10",
            "Default",
            "10001",
            "版本级",
            "hert_5g",
            "211231234_hert_5g",
            "self_dev",
            "clike",
            "CRM,BSP",
            "1",
            "27B_HERT",
            "codestyle,codemars,clang-tidy",
        ]
        content = build_csv_template(PROJECT_CSV_FIELDS, sample)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            'attachment; filename="code_quality_projects_template.csv"'
        )
        return response

    @action(
        detail=False,
        methods=["post"],
        url_path="import-csv",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_csv(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "请上传 CSV 文件。"}, status=status.HTTP_400_BAD_REQUEST)
        result = import_projects_from_csv(file_obj)
        return Response(result)


class RuleBaseViewSet(viewsets.ModelViewSet):
    serializer_class = RuleBaseSerializer
    pagination_class = CodeQualityPagination
    lookup_field = "auto_id"

    def get_queryset(self):
        request = cast(Request, self.request)
        return filter_rules_queryset(
            RuleBase.objects.all().order_by("auto_id"),
            request.query_params,
        )

    def _resolve_scope_queryset(self, scope: str, ids: list[int], filters: Mapping[str, Any]):
        if scope == "ids":
            return RuleBase.objects.filter(auto_id__in=ids).order_by("auto_id")
        return filter_rules_queryset(
            RuleBase.objects.all().order_by("auto_id"),
            filters,
        )

    @action(detail=False, methods=["get"], url_path="filter-options")
    def filter_options(self, request):
        search_version = request.query_params.get("search_version", "").strip()
        versions = sorted(
            v for v in RuleBase.objects.values_list("search_version", flat=True).distinct() if v
        )
        qs = RuleBase.objects.all()
        if search_version:
            qs = qs.filter(search_version=search_version)
        now = timezone.now()
        return Response(
            {
                "search_versions": versions,
                "summary": {
                    "total_rules": qs.count(),
                    "new_rules": qs.filter(type=RuleBase.TYPE_NEW).count(),
                    "expired_new_rules": qs.filter(
                        type=RuleBase.TYPE_NEW,
                        new_rule_expire__isnull=False,
                        new_rule_expire__lte=now,
                    ).count(),
                    "expiring_soon_rules": qs.filter(
                        type=RuleBase.TYPE_NEW,
                        new_rule_expire__gt=now,
                        new_rule_expire__lte=now + timedelta(days=7),
                    ).count(),
                },
            }
        )

    @action(detail=False, methods=["get"], url_path="rule-sets")
    def rule_sets(self, request):
        search_version = request.query_params.get("search_version", "").strip()
        search = request.query_params.get("search", "").strip()
        now = timezone.now()
        soon_deadline = now + timedelta(days=7)

        qs = RuleBase.objects.all()
        if search_version:
            qs = qs.filter(search_version=search_version)
        if search:
            qs = qs.filter(whitebox_rule_set_id__icontains=search)

        aggregated = list(
            qs.values("search_version", "whitebox_rule_set_id")
            .annotate(
                rule_count=Count("auto_id"),
                new_rule_count=Count("auto_id", filter=Q(type=RuleBase.TYPE_NEW)),
                expired_new_rule_count=Count(
                    "auto_id",
                    filter=Q(
                        type=RuleBase.TYPE_NEW,
                        new_rule_expire__isnull=False,
                        new_rule_expire__lte=now,
                    ),
                ),
                expiring_soon_count=Count(
                    "auto_id",
                    filter=Q(
                        type=RuleBase.TYPE_NEW,
                        new_rule_expire__gt=now,
                        new_rule_expire__lte=soon_deadline,
                    ),
                ),
            )
            .order_by("search_version", "whitebox_rule_set_id")
        )

        proj_qs = CodeQualityProjectInfo.objects.exclude(whitebox_rule_set_id="")
        if search_version:
            proj_qs = proj_qs.filter(search_version=search_version)
        project_count_map = {
            (row["search_version"], row["whitebox_rule_set_id"]): row["cnt"]
            for row in proj_qs.values("search_version", "whitebox_rule_set_id").annotate(
                cnt=Count("id")
            )
        }

        for item in aggregated:
            key = (item["search_version"], item["whitebox_rule_set_id"])
            item["project_count"] = project_count_map.get(key, 0)

        return Response(aggregated)

    @action(detail=False, methods=["post"], url_path="batch-update")
    def batch_update(self, request):
        serializer = RuleBatchUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        matched_count = qs.count()
        act = data["action"]

        if data["dry_run"]:
            return Response({"matched_count": matched_count, "updated_count": 0})
        if matched_count == 0:
            return Response({"matched_count": 0, "updated_count": 0})

        if act == "set_new":
            updated_count = qs.update(
                type=RuleBase.TYPE_NEW,
                new_rule_expire=data.get("new_rule_expire"),
            )
            return Response({"matched_count": matched_count, "updated_count": updated_count})

        if act == "clear_new":
            updated_count = qs.update(type="", new_rule_expire=None)
            return Response({"matched_count": matched_count, "updated_count": updated_count})

        if act == "set_rule_set":
            updated_count = qs.update(whitebox_rule_set_id=data["whitebox_rule_set_id"])
            return Response({"matched_count": matched_count, "updated_count": updated_count})

        if data.get("new_rule_expire"):
            updated_count = qs.update(
                type=RuleBase.TYPE_NEW,
                new_rule_expire=data["new_rule_expire"],
            )
            return Response({"matched_count": matched_count, "updated_count": updated_count})

        return Response(extend_rule_expire(qs, data["extend_days"], dry_run=False))

    @action(detail=False, methods=["post"], url_path="batch-replace")
    def batch_replace(self, request):
        serializer = RuleBatchReplaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        result = batch_replace_queryset(
            queryset=qs,
            replacements=data["replacements"],
            allowed_fields=RULE_REPLACEABLE_FIELDS,
            pk_field="auto_id",
            label_field="rule_id",
            dry_run=data["dry_run"],
        )
        return Response(result)

    @action(detail=False, methods=["post"], url_path="batch-delete")
    def batch_delete(self, request):
        serializer = BatchDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = self._resolve_scope_queryset(
            data["scope"], data.get("ids", []), data.get("filters", {})
        )
        matched_count = qs.count()
        pairs = list(qs.values_list("search_version", "whitebox_rule_set_id").distinct())
        affected_project_count = 0
        if pairs:
            q_cond = Q()
            for ver, rs in pairs:
                q_cond |= Q(search_version=ver, whitebox_rule_set_id=rs)
            affected_project_count = CodeQualityProjectInfo.objects.filter(q_cond).count()

        if data["dry_run"]:
            return Response(
                {
                    "matched_count": matched_count,
                    "deleted_count": 0,
                    "affected_project_count": affected_project_count,
                }
            )
        deleted_count, _ = qs.delete()
        return Response(
            {
                "matched_count": matched_count,
                "deleted_count": deleted_count,
                "affected_project_count": affected_project_count,
            }
        )

    @action(detail=False, methods=["post"], url_path="clone")
    def clone(self, request):
        serializer = RuleCloneSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        qs = RuleBase.objects.filter(search_version=data["source_search_version"]).order_by(
            "auto_id"
        )
        if data.get("source_rule_set_id"):
            qs = qs.filter(whitebox_rule_set_id=data["source_rule_set_id"])

        result = clone_rules_to_version(
            queryset=qs,
            target_search_version=data["target_search_version"],
            replacements=data.get("replacements", []),
            target_rule_set_id=data.get("target_rule_set_id", ""),
            keep_new_flag=data["keep_new_flag"],
            new_rule_expire_override=data.get("new_rule_expire_override"),
            dry_run=data["dry_run"],
        )
        return Response(result)

    @action(detail=False, methods=["post"], url_path="cleanup-expired")
    def cleanup_expired(self, request):
        serializer = CleanupExpiredSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = cleanup_expired_new_rules(
            dry_run=data["dry_run"],
            search_version=data.get("search_version", ""),
        )
        return Response(result)

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        qs = self.filter_queryset(self.get_queryset())
        content = export_csv_content(qs, RULE_CSV_FIELDS)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="rule_base.csv"'
        return response

    @action(detail=False, methods=["get"], url_path="import-template")
    def import_template(self, request):
        sample = [
            "27B",
            "27B_HERT",
            "G.MEM.01",
            "G.MEM.01.SUB1",
            "RULE_MEM_001",
            "new",
            "2027-03-31T23:59:59+08:00",
        ]
        content = build_csv_template(RULE_CSV_FIELDS, sample)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="rule_base_template.csv"'
        return response

    @action(
        detail=False,
        methods=["post"],
        url_path="import-csv",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_csv(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "请上传 CSV 文件。"}, status=status.HTTP_400_BAD_REQUEST)
        result = import_rules_from_csv(file_obj)
        return Response(result)
