from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Group, Project, WhiteListRule
from .pagination import BuildCheckPagination
from .serializers import (
    BatchBindProjectsSerializer,
    BatchBindRulesSerializer,
    GroupSerializer,
    ProjectSerializer,
    WhiteListRuleSerializer,
)


class GroupViewSet(viewsets.ModelViewSet):
    serializer_class = GroupSerializer
    pagination_class = BuildCheckPagination

    def get_queryset(self):
        qs = Group.objects.annotate(project_count=Count("projects", distinct=True)).order_by(
            "group_name", "search_version", "c_version", "id"
        )
        search = self.request.query_params.get("search", "").strip()
        search_version = self.request.query_params.get("search_version", "").strip()
        c_version = self.request.query_params.get("c_version", "").strip()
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
        search = self.request.query_params.get("search", "").strip()
        group_id = self.request.query_params.get("group", "").strip()
        search_version = self.request.query_params.get("search_version", "").strip()
        c_version = self.request.query_params.get("c_version", "").strip()
        rule_id = self.request.query_params.get("rule", "").strip()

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


class WhiteListRuleViewSet(viewsets.ModelViewSet):
    serializer_class = WhiteListRuleSerializer
    pagination_class = BuildCheckPagination

    def get_queryset(self):
        qs = WhiteListRule.objects.annotate(
            project_count=Count("projects", distinct=True)
        ).order_by("-update_at", "-id")
        search = self.request.query_params.get("search", "").strip()
        project_id = self.request.query_params.get("project", "").strip()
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
