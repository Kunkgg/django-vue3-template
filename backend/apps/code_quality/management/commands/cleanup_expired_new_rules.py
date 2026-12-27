from django.core.management.base import BaseCommand

from apps.code_quality.services import cleanup_expired_new_rules


class Command(BaseCommand):
    help = "清理已超过 new_rule_expire 时间的新规则标志（将 type 置为空）"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="仅统计待清理条数，不实际修改数据库",
        )
        parser.add_argument(
            "--search-version",
            type=str,
            default="",
            help="仅清理指定 search_version 下的过期新规则",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        search_version = options["search_version"].strip()
        result = cleanup_expired_new_rules(dry_run=dry_run, search_version=search_version)
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"[DRY-RUN] 命中已过期新规则 {result['matched_count']} 条，未执行修改。"
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"已清理过期新规则 {result['cleaned_count']} / {result['matched_count']} 条。"
                )
            )
