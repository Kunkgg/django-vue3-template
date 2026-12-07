from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Group, Issue, Project, Summary, WhiteListRule

User = get_user_model()


class BuildCheckApiTests(APITestCase):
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
        self.assertEqual(project.summaries.count(), 1)
        self.assertEqual(summary.issues.count(), 1)

        project.delete()
        self.assertEqual(Summary.objects.count(), 0)
        self.assertEqual(Issue.objects.count(), 0)
