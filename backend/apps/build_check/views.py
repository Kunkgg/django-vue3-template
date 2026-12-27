from collections import defaultdict
from typing import cast

from django.db import transaction
from django.db.models import Count, F, OuterRef, ProtectedError, Q, Subquery
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Group, Issue, Project, Summary, WhiteListRule
from .pagination import BuildCheckPagination
from .serializers import (
    BatchBindProjectsSerializer,
    BatchBindRulesSerializer,
    GroupSerializer,
    IssueDetailSerializer,
    ProjectAlertOverviewSerializer,
    ProjectSerializer,
    SummaryItemSerializer,
    WhiteListRuleSerializer,
)
from .services import get_project_whitelist_tokens


class GroupViewSet(viewsets.ModelViewSet):
    serializer_class = GroupSerializer
    pagination_class = BuildCheckPagination

    def get_queryset(self):
        qs = Group.objects.annotate(project_count=Count("projects", distinct=True)).order_by(
            "group_name", "search_version", "c_version", "id"
        )
        request = cast(Request, self.request)
        search = request.query_params.get("search", "").strip()
        search_version = request.query_params.get("search_version", "").strip()
        c_version = request.query_params.get("c_version", "").strip()
        if search:
            qs = qs.filter(
                Q(group_name__icontains=search)
                | Q(search_version__icontains=search)
                | Q(c_version__icontains=search)
            )
        if search_version:
            qs = qs.filter(search_version=search_version)
        if c_version:
            qs = qs.filter(c_version=c_version)
        return qs

    def list(self, request, *args, **kwargs):
        if request.query_params.get("all", "").lower() in ("1", "true", "yes"):
            queryset = self.filter_queryset(self.get_queryset())
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)
        return super().list(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
        except ProtectedError:
            return Response(
                {"detail": "该组件分组下仍有关联工程，请先调整或删除关联工程后再删除。"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    pagination_class = BuildCheckPagination

    def get_queryset(self):
        qs = (
            Project.objects.select_related("group")
            .prefetch_related("white_list_rules")
            .annotate(white_list_rule_count=Count("white_list_rules", distinct=True))
            .order_by("id")
        )
        request = cast(Request, self.request)
        search = request.query_params.get("search", "").strip()
        group_id = request.query_params.get("group", "").strip()
        search_version = request.query_params.get("search_version", "").strip()
        c_version = request.query_params.get("c_version", "").strip()
        rule_id = request.query_params.get("rule", "").strip()

        if search:
            qs = qs.filter(
                Q(project_name__icontains=search)
                | Q(branch_name__icontains=search)
                | Q(group__group_name__icontains=search)
            )
        if group_id:
            qs = qs.filter(group_id=group_id)
        if search_version:
            qs = qs.filter(group__search_version=search_version)
        if c_version:
            qs = qs.filter(group__c_version=c_version)
        if rule_id:
            qs = qs.filter(white_list_rules__id=rule_id).distinct()
        return qs

    @action(detail=False, methods=["post"], url_path="batch-bind-rules")
    def batch_bind_rules(self, request):
        serializer = BatchBindRulesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        raw_project_ids = list(dict.fromkeys(serializer.validated_data["project_ids"]))
        raw_rule_ids = list(dict.fromkeys(serializer.validated_data["rule_ids"]))
        mode = serializer.validated_data["mode"]

        valid_project_ids = list(
            Project.objects.filter(id__in=raw_project_ids).values_list("id", flat=True)
        )
        if not valid_project_ids:
            return Response(
                {"detail": "未找到有效的工程记录。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        valid_rule_ids = list(
            WhiteListRule.objects.filter(id__in=raw_rule_ids).values_list("id", flat=True)
        )
        if raw_rule_ids and len(valid_rule_ids) != len(raw_rule_ids):
            return Response(
                {"detail": "存在无效的白名单规则 ID。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        through_model = Project.white_list_rules.through
        with transaction.atomic():
            if mode == "add":
                links = [
                    through_model(project_id=pid, whitelistrule_id=rid)
                    for pid in valid_project_ids
                    for rid in valid_rule_ids
                ]
                through_model.objects.bulk_create(links, ignore_conflicts=True)
            elif mode == "remove":
                through_model.objects.filter(
                    project_id__in=valid_project_ids,
                    whitelistrule_id__in=valid_rule_ids,
                ).delete()
            elif mode == "replace":
                through_model.objects.filter(project_id__in=valid_project_ids).delete()
                if valid_rule_ids:
                    links = [
                        through_model(project_id=pid, whitelistrule_id=rid)
                        for pid in valid_project_ids
                        for rid in valid_rule_ids
                    ]
                    through_model.objects.bulk_create(links, ignore_conflicts=True)

        return Response(
            {
                "mode": mode,
                "project_count": len(valid_project_ids),
                "rule_count": len(valid_rule_ids),
            }
        )

    @action(detail=True, methods=["get"], url_path="summaries")
    def summaries(self, request, pk=None):
        project = self.get_object()
        whitelist_tokens = get_project_whitelist_tokens(project)
        filtered_expr = (
            Count("issues", filter=Q(issues__rule_name__in=whitelist_tokens))
            if whitelist_tokens
            else Count("issues", filter=Q(pk__isnull=True))
        )
        qs = (
            Summary.objects.filter(project=project)
            .annotate(
                total_issue_count=Count("issues"),
                filtered_issue_count=filtered_expr,
            )
            .annotate(active_issue_count=F("total_issue_count") - F("filtered_issue_count"))
            .order_by("-start_time", "-id")
        )
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = SummaryItemSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = SummaryItemSerializer(qs, many=True)
        return Response(serializer.data)


class WhiteListRuleViewSet(viewsets.ModelViewSet):
    serializer_class = WhiteListRuleSerializer
    pagination_class = BuildCheckPagination

    def get_queryset(self):
        qs = WhiteListRule.objects.annotate(
            project_count=Count("projects", distinct=True)
        ).order_by("-update_at", "-id")
        request = cast(Request, self.request)
        search = request.query_params.get("search", "").strip()
        project_id = request.query_params.get("project", "").strip()
        if search:
            qs = qs.filter(
                Q(rule_id__icontains=search)
                | Q(rule_name__icontains=search)
                | Q(description__icontains=search)
                | Q(remark__icontains=search)
            )
        if project_id:
            qs = qs.filter(projects__id=project_id).distinct()
        return qs

    @action(detail=False, methods=["post"], url_path="batch-bind-projects")
    def batch_bind_projects(self, request):
        serializer = BatchBindProjectsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        raw_rule_ids = list(dict.fromkeys(serializer.validated_data["rule_ids"]))
        raw_project_ids = list(dict.fromkeys(serializer.validated_data["project_ids"]))
        mode = serializer.validated_data["mode"]

        valid_rule_ids = list(
            WhiteListRule.objects.filter(id__in=raw_rule_ids).values_list("id", flat=True)
        )
        if not valid_rule_ids:
            return Response(
                {"detail": "未找到有效的白名单规则记录。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        valid_project_ids = list(
            Project.objects.filter(id__in=raw_project_ids).values_list("id", flat=True)
        )
        if not valid_project_ids:
            return Response(
                {"detail": "未找到有效的工程记录。"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        through_model = Project.white_list_rules.through
        with transaction.atomic():
            if mode == "add":
                links = [
                    through_model(project_id=pid, whitelistrule_id=rid)
                    for pid in valid_project_ids
                    for rid in valid_rule_ids
                ]
                through_model.objects.bulk_create(links, ignore_conflicts=True)
            elif mode == "remove":
                through_model.objects.filter(
                    project_id__in=valid_project_ids,
                    whitelistrule_id__in=valid_rule_ids,
                ).delete()

        return Response(
            {
                "mode": mode,
                "rule_count": len(valid_rule_ids),
                "project_count": len(valid_project_ids),
            }
        )


def _build_alert_rows(projects: list[Project]) -> list[dict]:
    summary_ids = [
        sid for p in projects if (sid := getattr(p, "latest_summary_id", None)) is not None
    ]
    summaries_map = {s.id: s for s in Summary.objects.filter(id__in=summary_ids)}
    issues_by_summary: dict[int, list[str]] = defaultdict(list)
    if summary_ids:
        for sid, rule_name in Issue.objects.filter(summary_id__in=summary_ids).values_list(
            "summary_id", "rule_name"
        ):
            issues_by_summary[sid].append(rule_name)

    rows = []
    for project in projects:
        sid = getattr(project, "latest_summary_id", None)
        summary = summaries_map.get(sid) if sid else None
        if summary is None:
            rows.append(
                {
                    "id": project.id,
                    "project_name": project.project_name,
                    "branch_name": project.branch_name,
                    "group": project.group_id,
                    "group_detail": project.group,
                    "latest_summary": None,
                    "active_issue_count": None,
                    "filtered_issue_count": None,
                    "total_issue_count": None,
                }
            )
            continue

        whitelist_tokens = get_project_whitelist_tokens(project)
        rule_names = issues_by_summary.get(summary.id, [])
        total_count = len(rule_names)
        filtered_count = (
            sum(1 for name in rule_names if name in whitelist_tokens) if whitelist_tokens else 0
        )
        active_count = total_count - filtered_count

        summary.total_issue_count = total_count
        summary.filtered_issue_count = filtered_count
        summary.active_issue_count = active_count

        rows.append(
            {
                "id": project.id,
                "project_name": project.project_name,
                "branch_name": project.branch_name,
                "group": project.group_id,
                "group_detail": project.group,
                "latest_summary": summary,
                "active_issue_count": active_count,
                "filtered_issue_count": filtered_count,
                "total_issue_count": total_count,
            }
        )
    return rows


class AlertOverviewView(APIView):
    pagination_class = BuildCheckPagination

    def get(self, request):
        latest_summary_sq = (
            Summary.objects.filter(project_id=OuterRef("pk"))
            .order_by("-start_time", "-id")
            .values("id")[:1]
        )
        qs = (
            Project.objects.select_related("group")
            .prefetch_related("white_list_rules")
            .annotate(latest_summary_id=Subquery(latest_summary_sq))
            .order_by("id")
        )

        search = request.query_params.get("search", "").strip()
        group_id = request.query_params.get("group", "").strip()
        search_version = request.query_params.get("search_version", "").strip()
        c_version = request.query_params.get("c_version", "").strip()
        only_with_alerts = request.query_params.get("only_with_alerts", "").lower() in (
            "1",
            "true",
            "yes",
        )

        if search:
            qs = qs.filter(
                Q(project_name__icontains=search)
                | Q(branch_name__icontains=search)
                | Q(group__group_name__icontains=search)
            )
        if group_id:
            qs = qs.filter(group_id=group_id)
        if search_version:
            qs = qs.filter(group__search_version=search_version)
        if c_version:
            qs = qs.filter(group__c_version=c_version)

        paginator = self.pagination_class()
        if only_with_alerts:
            candidate_projects = list(qs.filter(latest_summary_id__isnull=False))
            all_rows = [
                row
                for row in _build_alert_rows(candidate_projects)
                if (row["active_issue_count"] or 0) > 0
            ]
            page_rows = paginator.paginate_queryset(all_rows, request, view=self)
            serializer = ProjectAlertOverviewSerializer(page_rows, many=True)
            return paginator.get_paginated_response(serializer.data)

        page_projects = paginator.paginate_queryset(qs, request, view=self)
        rows = _build_alert_rows(list(page_projects))
        serializer = ProjectAlertOverviewSerializer(rows, many=True)
        return paginator.get_paginated_response(serializer.data)


class SummaryIssuesView(APIView):
    pagination_class = BuildCheckPagination

    def get(self, request, summary_id: int):
        summary = get_object_or_404(
            Summary.objects.select_related("project", "project__group").prefetch_related(
                "project__white_list_rules"
            ),
            pk=summary_id,
        )
        project = summary.project
        whitelist_tokens = get_project_whitelist_tokens(project)

        base_qs = Issue.objects.filter(summary=summary).order_by("id")
        total_count = base_qs.count()
        filtered_count = (
            base_qs.filter(rule_name__in=whitelist_tokens).count() if whitelist_tokens else 0
        )
        active_count = total_count - filtered_count

        status_filter = request.query_params.get("status", "active").strip().lower()
        if status_filter == "filtered":
            qs = (
                base_qs.filter(rule_name__in=whitelist_tokens)
                if whitelist_tokens
                else base_qs.none()
            )
        elif status_filter == "all":
            qs = base_qs
        else:
            status_filter = "active"
            qs = base_qs.exclude(rule_name__in=whitelist_tokens) if whitelist_tokens else base_qs

        search = request.query_params.get("search", "").strip()
        rule_name = request.query_params.get("rule_name", "").strip()
        if search:
            qs = qs.filter(
                Q(file_path__icontains=search)
                | Q(rule_name__icontains=search)
                | Q(src__icontains=search)
            )
        if rule_name:
            qs = qs.filter(rule_name=rule_name)

        paginator = self.pagination_class()
        page_issues = paginator.paginate_queryset(qs, request, view=self)
        for item in page_issues:
            item.is_whitelisted = item.rule_name in whitelist_tokens

        serializer = IssueDetailSerializer(page_issues, many=True)
        resp = paginator.get_paginated_response(serializer.data)
        resp.data["summary"] = {
            "id": summary.id,
            "start_time": summary.start_time,
            "url": summary.url,
            "project_id": project.id,
            "project_name": project.project_name,
            "branch_name": project.branch_name,
            "group_name": project.group.group_name,
            "search_version": project.group.search_version,
            "c_version": project.group.c_version,
        }
        resp.data["counts"] = {
            "active": active_count,
            "filtered": filtered_count,
            "total": total_count,
        }
        resp.data["status"] = status_filter
        return resp
