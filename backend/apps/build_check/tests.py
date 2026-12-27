from datetime import timedelta
from io import StringIO
from typing import Any

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .client import get_issues, get_summary
from .models import Group, Issue, Project, Summary, WhiteListRule

User = get_user_model()


class BuildCheckApiTests(APITestCase):
    client: Any

    def setUp(self):
        self.user = User.objects.create_user(
            username="bc_tester",
            password="testpass123",
            nickname="测试工程师",
        )
        self.other_user = User.objects.create_user(
            username="bc_colleague",
            password="testpass123",
            nickname="协作工程师",
        )

    def _authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.user)

    def test_endpoints_require_authentication(self):
        for name in (
            "build-check-group-list",
            "build-check-project-list",
            "build-check-whitelist-rule-list",
        ):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_group_crud_and_protect_constraint(self):
        self._authenticate()

        # Create
        create_resp = self.client.post(
            reverse("build-check-group-list"),
            {"group_name": "core-kernel", "search_version": "V5.0", "c_version": "C10"},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        group_id = create_resp.data["id"]

        # List with ?all=true returns plain list
        all_resp = self.client.get(reverse("build-check-group-list"), {"all": "true"})
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(all_resp.data, list)
        self.assertEqual(len(all_resp.data), 1)

        # Attach a project to verify PROTECT returns 409
        project = Project.objects.create(
            group_id=group_id,
            project_name="kernel-build",
            branch_name="main",
        )
        del_protected = self.client.delete(reverse("build-check-group-detail", args=[group_id]))
        self.assertEqual(del_protected.status_code, status.HTTP_409_CONFLICT)

        # Remove project, then delete succeeds
        project.delete()
        del_ok = self.client.delete(reverse("build-check-group-detail", args=[group_id]))
        self.assertEqual(del_ok.status_code, status.HTTP_204_NO_CONTENT)

    def test_project_crud_shared_across_users_and_unique_constraint(self):
        group = Group.objects.create(
            group_name="net-stack",
            search_version="V5.0",
            c_version="C10",
        )
        self._authenticate(self.user)

        create_resp = self.client.post(
            reverse("build-check-project-list"),
            {"group": group.id, "project_name": "net-core", "branch_name": "main"},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        project_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["group_detail"]["group_name"], "net-stack")

        # Duplicate (project_name, branch_name) rejected
        dup_resp = self.client.post(
            reverse("build-check-project-list"),
            {"group": group.id, "project_name": "net-core", "branch_name": "main"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Another authenticated user sees the same shared project
        self._authenticate(self.other_user)
        list_resp = self.client.get(
            reverse("build-check-project-list"),
            {"search": "net-core", "search_version": "V5.0"},
        )
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 1)
        self.assertEqual(list_resp.data["results"][0]["id"], project_id)

    def test_whitelist_rule_crud_and_bidirectional_batch_binding(self):
        self._authenticate()
        group = Group.objects.create(
            group_name="storage-engine",
            search_version="V5.1",
            c_version="C05",
        )
        p1 = Project.objects.create(group=group, project_name="store-a", branch_name="main")
        p2 = Project.objects.create(group=group, project_name="store-b", branch_name="main")

        r1_resp = self.client.post(
            reverse("build-check-whitelist-rule-list"),
            {
                "rule_id": "BC-101",
                "rule_name": "允许动态库路径",
                "description": "兼容旧版构建脚本",
                "remark": "审批通过",
            },
            format="json",
        )
        self.assertEqual(r1_resp.status_code, status.HTTP_201_CREATED)
        r1_id = r1_resp.data["id"]

        r2 = WhiteListRule.objects.create(rule_id="BC-102", rule_name="忽略第三方告警")
        r3 = WhiteListRule.objects.create(rule_id="BC-103", rule_name="跳过符号检查")

        # 1. Project-side batch ADD
        add_resp = self.client.post(
            reverse("build-check-project-batch-bind-rules"),
            {"project_ids": [p1.id, p2.id], "rule_ids": [r1_id, r2.id], "mode": "add"},
            format="json",
        )
        self.assertEqual(add_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(p1.white_list_rules.values_list("id", flat=True)), {r1_id, r2.id})
        self.assertEqual(set(p2.white_list_rules.values_list("id", flat=True)), {r1_id, r2.id})

        # 2. Project-side batch REMOVE
        rem_resp = self.client.post(
            reverse("build-check-project-batch-bind-rules"),
            {"project_ids": [p1.id], "rule_ids": [r1_id], "mode": "remove"},
            format="json",
        )
        self.assertEqual(rem_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(p1.white_list_rules.values_list("id", flat=True)), {r2.id})

        # 3. Project-side batch REPLACE
        rep_resp = self.client.post(
            reverse("build-check-project-batch-bind-rules"),
            {"project_ids": [p1.id, p2.id], "rule_ids": [r3.id], "mode": "replace"},
            format="json",
        )
        self.assertEqual(rep_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(p1.white_list_rules.values_list("id", flat=True)), {r3.id})
        self.assertEqual(set(p2.white_list_rules.values_list("id", flat=True)), {r3.id})

        # 4. Rule-side batch ADD projects
        rule_add = self.client.post(
            reverse("build-check-whitelist-rule-batch-bind-projects"),
            {"rule_ids": [r1_id, r2.id], "project_ids": [p1.id], "mode": "add"},
            format="json",
        )
        self.assertEqual(rule_add.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(p1.white_list_rules.values_list("id", flat=True)),
            {r1_id, r2.id, r3.id},
        )

        # 5. Rule-side batch REMOVE projects
        rule_rem = self.client.post(
            reverse("build-check-whitelist-rule-batch-bind-projects"),
            {"rule_ids": [r2.id, r3.id], "project_ids": [p1.id], "mode": "remove"},
            format="json",
        )
        self.assertEqual(rule_rem.status_code, status.HTTP_200_OK)
        self.assertEqual(set(p1.white_list_rules.values_list("id", flat=True)), {r1_id})

    def test_summary_and_issue_cascade_relationships(self):
        group = Group.objects.create(
            group_name="security-sdk",
            search_version="V5.1",
            c_version="C10",
        )
        project = Project.objects.create(group=group, project_name="sec-lib", branch_name="main")
        summary = Summary.objects.create(
            project=project,
            start_time=timezone.now(),
            url="https://codecheck.example.com/reports/1",
        )
        Issue.objects.create(
            summary=summary,
            file_path="src/build/CMakeLists.txt",
            src="set(CMAKE_CXX_FLAGS ...)",
            rule_name="BC-101",
        )
        self.assertEqual(Summary.objects.filter(project=project).count(), 1)
        self.assertEqual(Issue.objects.filter(summary=summary).count(), 1)

        project.delete()
        self.assertEqual(Summary.objects.count(), 0)
        self.assertEqual(Issue.objects.count(), 0)

    def test_mock_client_and_sync_command_filters(self):
        summary_dict = get_summary("demo-svc", "main")
        self.assertIsInstance(summary_dict, dict)
        self.assertIn("start_time", summary_dict)
        self.assertIn("url", summary_dict)

        issues_list = get_issues("demo-svc", "main")
        self.assertIsInstance(issues_list, list)
        self.assertGreater(len(issues_list), 0)
        self.assertTrue({"file_path", "src", "rule_name"}.issubset(issues_list[0].keys()))

        g_v5 = Group.objects.create(group_name="core", search_version="V5.0", c_version="C10")
        g_v6 = Group.objects.create(group_name="gw", search_version="V6.0", c_version="C01")
        p1 = Project.objects.create(group=g_v5, project_name="core-a", branch_name="main")
        p2 = Project.objects.create(group=g_v5, project_name="core-b", branch_name="dev")
        p3 = Project.objects.create(group=g_v6, project_name="gw-a", branch_name="main")

        # Filter by search_version
        out = StringIO()
        call_command("sync_build_check", search_version="V5.0", stdout=out)
        self.assertEqual(Summary.objects.filter(project__in=[p1, p2]).count(), 2)
        self.assertEqual(Summary.objects.filter(project=p3).count(), 0)
        self.assertGreater(Issue.objects.count(), 0)

        # Filter by project_id
        call_command("sync_build_check", project_id=[p3.id], stdout=StringIO())
        self.assertEqual(Summary.objects.filter(project=p3).count(), 1)

        # Combined filter (search_version + project_id)
        call_command(
            "sync_build_check",
            search_version="V5.0",
            project_id=[p1.id],
            stdout=StringIO(),
        )
        self.assertEqual(Summary.objects.filter(project=p1).count(), 2)
        self.assertEqual(Summary.objects.filter(project=p2).count(), 1)

    def test_alert_overview_history_and_drilldown_with_whitelist_filtering(self):
        self._authenticate()
        g1 = Group.objects.create(group_name="core-kernel", search_version="V5.0", c_version="C10")
        p1 = Project.objects.create(group=g1, project_name="kernel-a", branch_name="main")
        p2 = Project.objects.create(group=g1, project_name="kernel-b", branch_name="dev")

        # Bind 2 whitelist rules: one matches by rule_name, one matches by rule_id
        r1 = WhiteListRule.objects.create(rule_id="BC-001", rule_name="允许动态库路径")
        r2 = WhiteListRule.objects.create(rule_id="BC-002", rule_name="其他名称")
        p1.white_list_rules.add(r1, r2)

        now = timezone.now()
        older_summary = Summary.objects.create(
            project=p1,
            start_time=now - timedelta(hours=2),
            url="https://codecheck.example.com/r/old",
        )
        Issue.objects.create(
            summary=older_summary,
            file_path="a.c",
            src="int x;",
            rule_name="未豁免旧告警",
        )

        latest_summary = Summary.objects.create(
            project=p1,
            start_time=now,
            url="https://codecheck.example.com/r/new",
        )
        Issue.objects.bulk_create(
            [
                Issue(summary=latest_summary, file_path="f1.c", src="s1", rule_name="有效告警A"),
                Issue(summary=latest_summary, file_path="f2.c", src="s2", rule_name="有效告警B"),
                Issue(
                    summary=latest_summary,
                    file_path="f3.c",
                    src="s3",
                    rule_name="允许动态库路径",
                ),
                Issue(summary=latest_summary, file_path="f4.c", src="s4", rule_name="BC-002"),
            ]
        )

        # 1. Alert overview includes both scanned (p1) and unscanned (p2)
        overview_resp = self.client.get(reverse("build-check-alert-overview"))
        self.assertEqual(overview_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(overview_resp.data["count"], 2)
        by_id = {row["id"]: row for row in overview_resp.data["results"]}
        self.assertEqual(by_id[p1.id]["active_issue_count"], 2)
        self.assertEqual(by_id[p1.id]["filtered_issue_count"], 2)
        self.assertEqual(by_id[p1.id]["total_issue_count"], 4)
        self.assertEqual(by_id[p1.id]["latest_summary"]["id"], latest_summary.id)
        self.assertIsNone(by_id[p2.id]["latest_summary"])
        self.assertIsNone(by_id[p2.id]["active_issue_count"])

        # 2. only_with_alerts=true excludes unscanned project p2
        only_resp = self.client.get(
            reverse("build-check-alert-overview"),
            {"only_with_alerts": "true", "c_version": "C10"},
        )
        self.assertEqual(only_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(only_resp.data["count"], 1)
        self.assertEqual(only_resp.data["results"][0]["id"], p1.id)

        # 3. Project scan history returns newest first with counts
        hist_resp = self.client.get(reverse("build-check-project-summaries", args=[p1.id]))
        self.assertEqual(hist_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(hist_resp.data["count"], 2)
        self.assertEqual(hist_resp.data["results"][0]["id"], latest_summary.id)
        self.assertEqual(hist_resp.data["results"][0]["active_issue_count"], 2)
        self.assertEqual(hist_resp.data["results"][1]["id"], older_summary.id)
        self.assertEqual(hist_resp.data["results"][1]["active_issue_count"], 1)

        # 4. Drill-down issues: active / filtered / all
        active_resp = self.client.get(
            reverse("build-check-summary-issues", args=[latest_summary.id])
        )
        self.assertEqual(active_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(active_resp.data["counts"], {"active": 2, "filtered": 2, "total": 4})
        self.assertEqual(len(active_resp.data["results"]), 2)
        self.assertTrue(all(not item["is_whitelisted"] for item in active_resp.data["results"]))

        filtered_resp = self.client.get(
            reverse("build-check-summary-issues", args=[latest_summary.id]),
            {"status": "filtered"},
        )
        self.assertEqual(filtered_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered_resp.data["results"]), 2)
        self.assertTrue(all(item["is_whitelisted"] for item in filtered_resp.data["results"]))

        all_resp = self.client.get(
            reverse("build-check-summary-issues", args=[latest_summary.id]),
            {"status": "all", "search": "f1.c"},
        )
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(all_resp.data["count"], 1)
