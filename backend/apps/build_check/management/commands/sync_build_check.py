from django.core.management.base import BaseCommand

from apps.build_check.models import Project
from apps.build_check.services import sync_project_scan


class Command(BaseCommand):
    help = (
        "Fetch latest build_check summary and issues for matching projects "
        "(supports --search-version and --project-id filters)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--search-version",
            dest="search_version",
            type=str,
            default="",
            help="Filter projects by Group.search_version (e.g. V5.0).",
        )
        parser.add_argument(
            "--project-id",
            dest="project_id",
            type=int,
            nargs="+",
            default=None,
            help="Filter by one or more Project IDs (e.g. --project-id 1 2).",
        )

    def handle(self, *args, **options):
        search_version = (options.get("search_version") or "").strip()
        project_ids = options.get("project_id")

        qs = Project.objects.select_related("group").order_by("id")
        if search_version:
            qs = qs.filter(group__search_version=search_version)
        if project_ids:
            qs = qs.filter(id__in=project_ids)

        projects = list(qs)
        if not projects:
            self.stdout.write(self.style.WARNING("No matching projects found to sync."))
            return

        total_summaries = 0
        total_issues = 0
        for project in projects:
            summary, issue_count = sync_project_scan(project)
            total_summaries += 1
            total_issues += issue_count
            self.stdout.write(
                f"Synced project #{project.id} ({project.project_name}@{project.branch_name}) "
                f"-> summary #{summary.id} with {issue_count} issues."
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Sync complete: {total_summaries} summaries and {total_issues} issues created."
            )
        )
