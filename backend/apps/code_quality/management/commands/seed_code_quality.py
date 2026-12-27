from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.code_quality.models import CodeQualityProjectInfo, RuleBase, SummaryGroup

GROUP_NAMES = ["HERT BBU", "MARP", "SSP", "SAIE", "BTS_CTRL", "RAN_COMMON"]
VERSIONS = [
    ("27A", ["51C10", "51C20"]),
    ("27B", ["52C00", "52C10"]),
    ("28A", ["53C00", "53C10"]),
]
RULE_SET_SUFFIXES = ["HERT", "PYTHON", "MARP", "SSP", "LUA"]
SOURCE_TYPES = ["self_dev", "self_tool", "adapt", "risk_mbts", "bsdiy"]
LANS = ["clike", "python", "lua"]
SUB_GROUPS = [
    "CRM",
    "BSP",
    "others,hert_others,platform",
    "OAM,L2,L3",
    "PHY,DRV",
]
TOOL_COMBINATIONS = [
    "codestyle,codemars,clang-tidy,secbrella,cmetrics",
    "codestyle,codemars,secoptions",
    "cooddy,codex-soter,clang-tidy",
    "codestyle,secbrella",
]
RULE_FAMILIES = [
    ("G.MEM", "内存管理"),
    ("G.PTR", "空指针解引用"),
    ("G.SEC", "安全编码"),
    ("G.CON", "并发竞争"),
    ("G.FMT", "格式化安全"),
    ("G.ERR", "错误处理"),
]


class Command(BaseCommand):
    help = "灌入 Code Quality 工程配置与基线规则演示数据"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="清空现有 Code Quality 数据后重新灌入",
        )
        parser.add_argument(
            "--projects-per-version",
            type=int,
            default=40,
            help="每个 search_version 生成的工程配置条数（默认 40）",
        )
        parser.add_argument(
            "--rules-per-set",
            type=int,
            default=10,
            help="每个规则集生成的规则条数（默认 10）",
        )

    def handle(self, *args, **options):
        reset = options["reset"]
        projects_per_version = max(1, options["projects_per_version"])
        rules_per_set = max(1, options["rules_per_set"])

        with transaction.atomic():
            if reset:
                CodeQualityProjectInfo.objects.all().delete()
                RuleBase.objects.all().delete()
                SummaryGroup.objects.all().delete()

            groups: list[SummaryGroup] = []
            for name in GROUP_NAMES:
                grp, _ = SummaryGroup.objects.get_or_create(group_name=name)
                groups.append(grp)

            if RuleBase.objects.exists() or CodeQualityProjectInfo.objects.exists():
                self.stdout.write(
                    self.style.WARNING(
                        "已存在 Code Quality 数据，跳过灌入（如需重建请加 --reset）。"
                    )
                )
                return

            now = timezone.now()
            rules_to_create: list[RuleBase] = []
            for ver, _ in VERSIONS:
                for suffix in RULE_SET_SUFFIXES:
                    rule_set_id = f"{ver}_{suffix}"
                    for idx in range(rules_per_set):
                        fam_code, fam_desc = RULE_FAMILIES[idx % len(RULE_FAMILIES)]
                        rule_name = f"{fam_code}.{idx + 1:02d}"
                        sub_rule_name = f"{fam_desc}_子规则_{idx + 1}"
                        rule_id = f"{suffix}_{fam_code.replace('.', '_')}_{idx + 1:03d}"

                        rule_type = ""
                        expire_dt = None
                        if idx == 0:
                            rule_type = RuleBase.TYPE_NEW
                            expire_dt = now - timedelta(days=3)
                        elif idx == 1:
                            rule_type = RuleBase.TYPE_NEW
                            expire_dt = now + timedelta(days=4)
                        elif idx == 2:
                            rule_type = RuleBase.TYPE_NEW
                            expire_dt = now + timedelta(days=45)

                        rules_to_create.append(
                            RuleBase(
                                search_version=ver,
                                whitebox_rule_set_id=rule_set_id,
                                rule_name=rule_name,
                                sub_rule_name=sub_rule_name,
                                rule_id=rule_id,
                                type=rule_type,
                                new_rule_expire=expire_dt,
                            )
                        )
            RuleBase.objects.bulk_create(rules_to_create, batch_size=1000)

            projects_to_create: list[CodeQualityProjectInfo] = []
            for v_idx, (ver, c_suffixes) in enumerate(VERSIONS):
                for p_idx in range(projects_per_version):
                    grp = groups[p_idx % len(groups)]
                    c_suffix = c_suffixes[p_idx % len(c_suffixes)]
                    c_version = f"{grp.group_name} {c_suffix}"
                    lan = LANS[p_idx % len(LANS)]
                    proj_base = f"{grp.group_name.lower().replace(' ', '_')}_{lan}_{p_idx + 1:03d}"

                    if p_idx == projects_per_version - 1:
                        rule_set_id = ""
                    elif p_idx == projects_per_version - 2:
                        rule_set_id = f"{ver}_INVALID_SET"
                    else:
                        suffix = RULE_SET_SUFFIXES[p_idx % len(RULE_SET_SUFFIXES)]
                        rule_set_id = f"{ver}_{suffix}"

                    projects_to_create.append(
                        CodeQualityProjectInfo(
                            search_version=ver,
                            group_name=grp.group_name,
                            group_id=grp.id,
                            c_version=c_version,
                            domain="Default" if p_idx % 4 != 0 else "BranchDomain",
                            domain_id=f"{10000 + v_idx * 100 + (p_idx % 10)}",
                            data_type=(
                                CodeQualityProjectInfo.DATA_TYPE_FULL
                                if p_idx % 5 == 0
                                else CodeQualityProjectInfo.DATA_TYPE_VERSION
                            ),
                            project_name=proj_base,
                            project_real_name=f"{211230000 + v_idx * 1000 + p_idx}_{proj_base}",
                            source_type=SOURCE_TYPES[p_idx % len(SOURCE_TYPES)],
                            lan=lan,
                            sub_group=SUB_GROUPS[p_idx % len(SUB_GROUPS)],
                            code_level=1 if p_idx % 3 != 0 else 2,
                            whitebox_rule_set_id=rule_set_id,
                            support_tools=TOOL_COMBINATIONS[p_idx % len(TOOL_COMBINATIONS)],
                        )
                    )
            CodeQualityProjectInfo.objects.bulk_create(projects_to_create, batch_size=1000)

        self.stdout.write(
            self.style.SUCCESS(
                f"已灌入组件分组 {len(groups)} 条、基线规则 {len(rules_to_create)} 条、"
                f"工程配置 {len(projects_to_create)} 条。"
            )
        )
