from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import CodeQualityProjectInfo, RuleBase, SummaryGroup

User = get_user_model()


class CodeQualityApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ops_admin", password="password123")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.group_hert = SummaryGroup.objects.create(group_name="HERT BBU")
        self.group_marp = SummaryGroup.objects.create(group_name="MARP")

        now = timezone.now()
        self.rule_normal = RuleBase.objects.create(
            search_version="27B",
            whitebox_rule_set_id="27B_HERT",
            rule_name="G.MEM.01",
            sub_rule_name="MEM_LEAK",
            rule_id="R001",
            type="",
        )
        self.rule_new_expired = RuleBase.objects.create(
            search_version="27B",
            whitebox_rule_set_id="27B_HERT",
            rule_name="G.PTR.01",
            sub_rule_name="NULL_DEREF",
            rule_id="R002",
            type=RuleBase.TYPE_NEW,
            new_rule_expire=now - timedelta(days=2),
        )
        self.rule_new_active = RuleBase.objects.create(
            search_version="27B",
            whitebox_rule_set_id="27B_PYTHON",
            rule_name="G.SEC.01",
            sub_rule_name="EVAL_USE",
            rule_id="R003",
            type=RuleBase.TYPE_NEW,
            new_rule_expire=now + timedelta(days=5),
        )

        self.proj1 = CodeQualityProjectInfo.objects.create(
            search_version="27B",
            group_name=self.group_hert.group_name,
            group_id=self.group_hert.id,
            c_version="HERT BBU 51C10",
            domain="Default",
            domain_id="1001",
            data_type=CodeQualityProjectInfo.DATA_TYPE_VERSION,
            project_name="hert_4g_51c10",
            project_real_name="211231234_hert_4g_51c10",
            source_type="self_dev",
            lan="clike",
            sub_group="CRM,BSP",
            code_level=1,
            whitebox_rule_set_id="27B_HERT",
            support_tools="codestyle,codemars",
        )
        self.proj2 = CodeQualityProjectInfo.objects.create(
            search_version="27B",
            group_name=self.group_marp.group_name,
            group_id=self.group_marp.id,
            c_version="MARP 51C10",
            domain="Default",
            domain_id="1002",
            data_type=CodeQualityProjectInfo.DATA_TYPE_FULL,
            project_name="marp_5g_51c10",
            project_real_name="211231235_marp_5g_51c10",
            source_type="adapt",
            lan="python",
            sub_group="others",
            code_level=2,
            whitebox_rule_set_id="27B_MISSING",
            support_tools="secbrella",
        )
        self.proj3 = CodeQualityProjectInfo.objects.create(
            search_version="27B",
            group_name=self.group_hert.group_name,
            group_id=self.group_hert.id,
            c_version="HERT BBU 51C10",
            domain="Default",
            data_type=CodeQualityProjectInfo.DATA_TYPE_VERSION,
            project_name="hert_unbound",
            source_type="self_dev",
            lan="clike",
            code_level=1,
            whitebox_rule_set_id="",
            support_tools="codestyle",
        )

    def test_project_list_and_consistency_filter(self):
        resp = self.client.get("/api/code-quality/projects/", {"search_version": "27B"})
        self.assertEqual(resp.status_code, 200)
        by_id = {row["id"]: row for row in resp.json()["results"]}
        self.assertTrue(by_id[self.proj1.id]["rule_set_valid"])
        self.assertEqual(by_id[self.proj1.id]["rule_set_rule_count"], 2)
        self.assertFalse(by_id[self.proj2.id]["rule_set_valid"])
        self.assertIsNone(by_id[self.proj3.id]["rule_set_valid"])

        missing_resp = self.client.get(
            "/api/code-quality/projects/",
            {"rule_set_status": "missing"},
        )
        missing_data = missing_resp.json()
        self.assertEqual(missing_data["count"], 1)
        self.assertEqual(missing_data["results"][0]["id"], self.proj2.id)

        unbound_resp = self.client.get(
            "/api/code-quality/projects/",
            {"rule_set_status": "unbound"},
        )
        unbound_data = unbound_resp.json()
        self.assertEqual(unbound_data["count"], 1)
        self.assertEqual(unbound_data["results"][0]["id"], self.proj3.id)

    def test_project_create_autofills_group_and_normalizes_csv(self):
        resp = self.client.post(
            "/api/code-quality/projects/",
            {
                "search_version": "27B",
                "group_id": self.group_hert.id,
                "group_name": "",
                "c_version": "HERT BBU 52C00",
                "data_type": "版本级",
                "project_name": "hert_new",
                "sub_group": " CRM , BSP , CRM ",
                "support_tools": " codestyle, clang-tidy , ",
                "code_level": 1,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["group_name"], "HERT BBU")
        self.assertEqual(data["sub_group"], "CRM,BSP")
        self.assertEqual(data["support_tools"], "codestyle,clang-tidy")

    def test_project_batch_update_by_filter_and_token_modes(self):
        dry_resp = self.client.post(
            "/api/code-quality/projects/batch-update/",
            {
                "scope": "filter",
                "filters": {"search_version": "27B", "group_name": "HERT BBU"},
                "whitebox_rule_set_id": "27B_PYTHON",
                "support_tools": "clang-tidy",
                "support_tools_mode": "add",
                "dry_run": True,
            },
            format="json",
        )
        self.assertEqual(dry_resp.status_code, 200)
        dry_data = dry_resp.json()
        self.assertEqual(dry_data["matched_count"], 2)
        self.assertEqual(dry_data["updated_count"], 0)

        exec_resp = self.client.post(
            "/api/code-quality/projects/batch-update/",
            {
                "scope": "filter",
                "filters": {"search_version": "27B", "group_name": "HERT BBU"},
                "whitebox_rule_set_id": "27B_PYTHON",
                "support_tools": "clang-tidy",
                "support_tools_mode": "add",
                "dry_run": False,
            },
            format="json",
        )
        self.assertEqual(exec_resp.status_code, 200)
        self.assertEqual(exec_resp.json()["updated_count"], 2)

        self.proj1.refresh_from_db()
        self.proj3.refresh_from_db()
        self.assertEqual(self.proj1.whitebox_rule_set_id, "27B_PYTHON")
        self.assertEqual(self.proj1.support_tools, "codestyle,codemars,clang-tidy")
        self.assertEqual(self.proj3.support_tools, "codestyle,clang-tidy")

    def test_project_batch_replace_preview_and_apply(self):
        payload = {
            "scope": "filter",
            "filters": {"search_version": "27B"},
            "replacements": [
                {"field": "c_version", "find": "51C10", "replace": "52C00"},
                {"field": "project_name", "find": "51c10", "replace": "52c00"},
            ],
            "dry_run": True,
        }
        preview_resp = self.client.post(
            "/api/code-quality/projects/batch-replace/",
            payload,
            format="json",
        )
        self.assertEqual(preview_resp.status_code, 200)
        preview_data = preview_resp.json()
        self.assertEqual(preview_data["matched_count"], 3)
        self.assertEqual(preview_data["changed_count"], 3)
        self.assertEqual(preview_data["updated_count"], 0)
        self.assertTrue(len(preview_data["previews"]) > 0)

        payload["dry_run"] = False
        apply_resp = self.client.post(
            "/api/code-quality/projects/batch-replace/",
            payload,
            format="json",
        )
        self.assertEqual(apply_resp.status_code, 200)
        self.assertEqual(apply_resp.json()["updated_count"], 3)
        self.proj1.refresh_from_db()
        self.assertEqual(self.proj1.c_version, "HERT BBU 52C00")
        self.assertEqual(self.proj1.project_name, "hert_4g_52c00")

    def test_project_clone_version_with_replacements(self):
        resp = self.client.post(
            "/api/code-quality/projects/clone-version/",
            {
                "source_search_version": "27B",
                "target_search_version": "28A",
                "filters": {"group_name": "HERT BBU"},
                "replacements": [
                    {"field": "c_version", "find": "51C10", "replace": "53C00"},
                    {"field": "project_name", "find": "51c10", "replace": "53c00"},
                    {"field": "whitebox_rule_set_id", "find": "27B_", "replace": "28A_"},
                ],
                "dry_run": False,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["created_count"], 2)
        cloned = CodeQualityProjectInfo.objects.filter(
            search_version="28A", project_name="hert_4g_53c00"
        ).first()
        self.assertIsNotNone(cloned)
        assert cloned is not None
        self.assertEqual(cloned.c_version, "HERT BBU 53C00")
        self.assertEqual(cloned.whitebox_rule_set_id, "28A_HERT")

    def test_rule_sets_aggregation_and_cleanup_expired(self):
        rs_resp = self.client.get("/api/code-quality/rules/rule-sets/", {"search_version": "27B"})
        self.assertEqual(rs_resp.status_code, 200)
        by_name = {item["whitebox_rule_set_id"]: item for item in rs_resp.json()}
        self.assertEqual(by_name["27B_HERT"]["rule_count"], 2)
        self.assertEqual(by_name["27B_HERT"]["new_rule_count"], 1)
        self.assertEqual(by_name["27B_HERT"]["expired_new_rule_count"], 1)
        self.assertEqual(by_name["27B_HERT"]["project_count"], 1)
        self.assertEqual(by_name["27B_PYTHON"]["expiring_soon_count"], 1)

        out = StringIO()
        call_command("cleanup_expired_new_rules", "--dry-run", stdout=out)
        self.assertIn("1", out.getvalue())

        clean_resp = self.client.post(
            "/api/code-quality/rules/cleanup-expired/",
            {"search_version": "27B", "dry_run": False},
            format="json",
        )
        self.assertEqual(clean_resp.status_code, 200)
        self.assertEqual(clean_resp.json()["cleaned_count"], 1)
        self.rule_new_expired.refresh_from_db()
        self.rule_new_active.refresh_from_db()
        self.assertEqual(self.rule_new_expired.type, "")
        self.assertEqual(self.rule_new_active.type, RuleBase.TYPE_NEW)

    def test_rule_batch_update_and_clone(self):
        extend_resp = self.client.post(
            "/api/code-quality/rules/batch-update/",
            {
                "scope": "ids",
                "ids": [self.rule_normal.auto_id],
                "action": "extend_expire",
                "extend_days": 30,
                "dry_run": False,
            },
            format="json",
        )
        self.assertEqual(extend_resp.status_code, 200)
        self.rule_normal.refresh_from_db()
        self.assertEqual(self.rule_normal.type, RuleBase.TYPE_NEW)
        self.assertIsNotNone(self.rule_normal.new_rule_expire)

        clone_resp = self.client.post(
            "/api/code-quality/rules/clone/",
            {
                "source_search_version": "27B",
                "target_search_version": "28A",
                "source_rule_set_id": "27B_HERT",
                "replacements": [
                    {"field": "whitebox_rule_set_id", "find": "27B_", "replace": "28A_"}
                ],
                "keep_new_flag": False,
                "dry_run": False,
            },
            format="json",
        )
        self.assertEqual(clone_resp.status_code, 200)
        self.assertEqual(clone_resp.json()["created_count"], 2)
        cloned_rules = RuleBase.objects.filter(
            search_version="28A", whitebox_rule_set_id="28A_HERT"
        )
        self.assertEqual(cloned_rules.count(), 2)
        self.assertTrue(all(r.type == "" for r in cloned_rules))

    def test_csv_export_and_import(self):
        export_resp = self.client.get("/api/code-quality/projects/export-csv/")
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("hert_4g_51c10", export_resp.content.decode("utf-8-sig"))

        csv_body = (
            "search_version,group_name,group_id,c_version,domain,domain_id,data_type,"
            "project_name,project_real_name,source_type,lan,sub_group,code_level,"
            "whitebox_rule_set_id,support_tools\n"
            "28A,HERT BBU,,HERT BBU 53C00,Default,1009,版本级,csv_proj,999_csv_proj,"
            "self_dev,python,CRM,1,28A_HERT,codestyle\n"
        )
        upload = SimpleUploadedFile(
            "projects.csv", csv_body.encode("utf-8"), content_type="text/csv"
        )
        import_resp = self.client.post(
            "/api/code-quality/projects/import-csv/",
            {"file": upload},
            format="multipart",
        )
        self.assertEqual(import_resp.status_code, 200)
        import_data = import_resp.json()
        self.assertEqual(import_data["created_count"], 1)
        self.assertEqual(import_data["error_count"], 0)
        imported = CodeQualityProjectInfo.objects.get(project_name="csv_proj")
        self.assertEqual(imported.group_id, self.group_hert.id)

    def test_filter_options_are_deduplicated(self):
        proj_resp = self.client.get("/api/code-quality/projects/filter-options/")
        self.assertEqual(proj_resp.status_code, 200)
        proj_opts = proj_resp.json()
        for key in (
            "search_versions",
            "group_names",
            "c_versions",
            "source_types",
            "lans",
            "whitebox_rule_set_ids",
            "defined_rule_set_ids",
            "sub_groups",
            "support_tools",
        ):
            self.assertEqual(len(proj_opts[key]), len(set(proj_opts[key])), f"{key} 存在重复项")
        self.assertEqual(proj_opts["group_names"], ["HERT BBU", "MARP"])
        self.assertEqual(proj_opts["defined_rule_set_ids"], ["27B_HERT", "27B_PYTHON"])

        rule_resp = self.client.get("/api/code-quality/rules/filter-options/")
        self.assertEqual(rule_resp.status_code, 200)
        rule_opts = rule_resp.json()
        self.assertEqual(rule_opts["search_versions"], ["27B"])
