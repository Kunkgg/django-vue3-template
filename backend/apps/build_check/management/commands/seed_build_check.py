from django.core.management.base import BaseCommand

from apps.build_check.models import Group, Project, WhiteListRule

DEMO_GROUPS = [
    ("core-kernel", "V5.0", "C10"),
    ("core-kernel", "V5.0", "C20"),
    ("net-stack", "V5.0", "C10"),
    ("storage-engine", "V5.1", "C05"),
    ("security-sdk", "V5.1", "C10"),
    ("cloud-gateway", "V6.0", "C01"),
]

DEMO_BRANCHES = ["main", "release/v5", "dev"]


class Command(BaseCommand):
    help = "Idempotently seed demo groups, projects, and whitelist rules for build_check."

    def handle(self, *args, **options):
        groups = []
        created_groups = 0
        for group_name, search_version, c_version in DEMO_GROUPS:
            group, created = Group.objects.get_or_create(
                group_name=group_name,
                search_version=search_version,
                c_version=c_version,
            )
            groups.append(group)
            if created:
                created_groups += 1

        rules = []
        created_rules = 0
        for idx in range(1, 26):
            rule, created = WhiteListRule.objects.get_or_create(
                rule_id=f"BC-{idx:03d}",
                defaults={
                    "rule_name": f"构建规范豁免规则 #{idx:02d}",
                    "description": f"允许特定组件在构建脚本中跳过第 {idx} 号非阻塞检查项。",
                    "remark": "历史遗留模块兼容" if idx % 2 == 0 else "第三方依赖构建目录豁免",
                },
            )
            rules.append(rule)
            if created:
                created_rules += 1

        projects = []
        created_projects = 0
        for idx in range(1, 26):
            group = groups[(idx - 1) % len(groups)]
            branch = DEMO_BRANCHES[(idx - 1) % len(DEMO_BRANCHES)]
            project, created = Project.objects.get_or_create(
                project_name=f"{group.group_name}-svc-{idx:02d}",
                branch_name=branch,
                defaults={"group": group},
            )
            projects.append(project)
            if created:
                created_projects += 1
                # Attach 2~4 initial rules on first creation
                start = (idx - 1) % 20
                project.white_list_rules.add(*rules[start : start + (idx % 3 + 2)])

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed build_check complete: "
                f"+{created_groups} groups (total {Group.objects.count()}), "
                f"+{created_projects} projects (total {Project.objects.count()}), "
                f"+{created_rules} rules (total {WhiteListRule.objects.count()})."
            )
        )
