from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .client import get_issues, get_summary
from .models import Issue, Project, Summary


def _normalize_start_time(value):
    if value is None:
        return timezone.now()
    if isinstance(value, str):
        parsed = parse_datetime(value)
        if parsed is None:
            return timezone.now()
        return timezone.make_aware(parsed) if timezone.is_naive(parsed) else parsed
    if timezone.is_naive(value):
        return timezone.make_aware(value)
    return value


def get_project_whitelist_tokens(project: Project) -> set[str]:
    """Return the set of rule_name / rule_id tokens whitelisted for a project."""
    tokens: set[str] = set()
    for rule in project.white_list_rules.all():
        if rule.rule_name:
            tokens.add(rule.rule_name)
        if rule.rule_id:
            tokens.add(rule.rule_id)
    return tokens


def sync_project_scan(project: Project) -> tuple[Summary, int]:
    """Fetch summary & issues for a single project and persist them atomically."""
    summary_data = get_summary(project.project_name, project.branch_name)
    issues_data = get_issues(project.project_name, project.branch_name)

    with transaction.atomic():
        summary = Summary.objects.create(
            project=project,
            start_time=_normalize_start_time(summary_data.get("start_time")),
            url=summary_data.get("url", ""),
        )
        issue_objs = [
            Issue(
                summary=summary,
                file_path=item.get("file_path", ""),
                src=item.get("src", ""),
                rule_name=item.get("rule_name", ""),
            )
            for item in issues_data
        ]
        if issue_objs:
            Issue.objects.bulk_create(issue_objs)

    return summary, len(issue_objs)
