import csv
import io
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Count, QuerySet
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from .models import CodeQualityProjectInfo, RuleBase, SummaryGroup

BULK_BATCH_SIZE = 1000

PROJECT_REPLACEABLE_FIELDS = (
    "search_version",
    "group_name",
    "c_version",
    "domain",
    "domain_id",
    "project_name",
    "project_real_name",
    "source_type",
    "lan",
    "sub_group",
    "whitebox_rule_set_id",
    "support_tools",
)

RULE_REPLACEABLE_FIELDS = (
    "search_version",
    "whitebox_rule_set_id",
    "rule_name",
    "sub_rule_name",
    "rule_id",
)

PROJECT_CSV_FIELDS = (
    "search_version",
    "group_name",
    "group_id",
    "c_version",
    "domain",
    "domain_id",
    "data_type",
    "project_name",
    "project_real_name",
    "source_type",
    "lan",
    "sub_group",
    "code_level",
    "whitebox_rule_set_id",
    "support_tools",
)

RULE_CSV_FIELDS = (
    "search_version",
    "whitebox_rule_set_id",
    "rule_name",
    "sub_rule_name",
    "rule_id",
    "type",
    "new_rule_expire",
)


def normalize_csv_tokens(value: str | Sequence[str] | None) -> str:
    if value is None:
        return ""
    raw_items: list[str]
    if isinstance(value, str):
        raw_items = value.split(",")
    else:
        raw_items = [str(item) for item in value]
    seen: list[str] = []
    for item in raw_items:
        token = item.strip()
        if token and token not in seen:
            seen.append(token)
    return ",".join(seen)


def split_csv_tokens(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def apply_csv_token_update(existing: str, incoming: str | Sequence[str], mode: str) -> str:
    new_tokens = split_csv_tokens(normalize_csv_tokens(incoming))
    if mode == "replace":
        return ",".join(new_tokens)
    current = split_csv_tokens(existing)
    if mode == "add":
        for token in new_tokens:
            if token not in current:
                current.append(token)
        return ",".join(current)
    if mode == "remove":
        remove_set = set(new_tokens)
        return ",".join(token for token in current if token not in remove_set)
    return existing


def get_valid_rule_set_map(
    search_versions: Iterable[str] | None = None,
) -> dict[tuple[str, str], int]:
    qs = RuleBase.objects.all()
    if search_versions is not None:
        version_list = [v for v in set(search_versions) if v]
        if not version_list:
            return {}
        qs = qs.filter(search_version__in=version_list)
    rows = qs.values("search_version", "whitebox_rule_set_id").annotate(rule_count=Count("auto_id"))
    return {(row["search_version"], row["whitebox_rule_set_id"]): row["rule_count"] for row in rows}


def batch_replace_queryset(
    queryset: QuerySet,
    replacements: list[dict[str, str]],
    allowed_fields: Sequence[str],
    pk_field: str,
    label_field: str,
    dry_run: bool = False,
    preview_limit: int = 20,
) -> dict[str, Any]:
    allowed_set = set(allowed_fields)
    valid_rules = [
        rule for rule in replacements if rule.get("field") in allowed_set and rule.get("find")
    ]
    if not valid_rules:
        return {
            "matched_count": queryset.count(),
            "changed_count": 0,
            "updated_count": 0,
            "previews": [],
        }

    target_fields = list(dict.fromkeys(rule["field"] for rule in valid_rules))
    matched_count = queryset.count()
    to_update: list[Any] = []
    previews: list[dict[str, Any]] = []
    changed_count = 0

    for obj in queryset.iterator(chunk_size=BULK_BATCH_SIZE):
        row_changes: dict[str, dict[str, str]] = {}
        for field in target_fields:
            original = getattr(obj, field) or ""
            updated = original
            for rule in valid_rules:
                if rule["field"] == field:
                    updated = updated.replace(rule["find"], rule.get("replace", ""))
            if updated != original:
                row_changes[field] = {"before": original, "after": updated}
                setattr(obj, field, updated)

        if row_changes:
            changed_count += 1
            if len(previews) < preview_limit:
                previews.append(
                    {
                        "id": getattr(obj, pk_field),
                        "label": getattr(obj, label_field),
                        "changes": row_changes,
                    }
                )
            if not dry_run:
                to_update.append(obj)

    updated_count = 0
    if not dry_run and to_update:
        model = queryset.model
        with transaction.atomic():
            for idx in range(0, len(to_update), BULK_BATCH_SIZE):
                batch = to_update[idx : idx + BULK_BATCH_SIZE]
                model.objects.bulk_update(batch, target_fields, batch_size=BULK_BATCH_SIZE)
                updated_count += len(batch)

    return {
        "matched_count": matched_count,
        "changed_count": changed_count,
        "updated_count": updated_count,
        "previews": previews,
    }


def clone_projects_to_version(
    queryset: QuerySet[CodeQualityProjectInfo],
    target_search_version: str,
    replacements: list[dict[str, str]],
    dry_run: bool = False,
    preview_limit: int = 20,
) -> dict[str, Any]:
    allowed_set = set(PROJECT_REPLACEABLE_FIELDS) - {"search_version"}
    valid_rules = [
        rule for rule in replacements if rule.get("field") in allowed_set and rule.get("find")
    ]

    source_count = queryset.count()
    clones: list[CodeQualityProjectInfo] = []
    previews: list[dict[str, Any]] = []

    for obj in queryset.iterator(chunk_size=BULK_BATCH_SIZE):
        data = {field: getattr(obj, field) for field in PROJECT_CSV_FIELDS}
        before_snapshot = {
            "search_version": obj.search_version,
            "c_version": obj.c_version,
            "project_name": obj.project_name,
            "whitebox_rule_set_id": obj.whitebox_rule_set_id,
        }
        data["search_version"] = target_search_version
        for rule in valid_rules:
            field = rule["field"]
            current_val = data.get(field)
            if isinstance(current_val, str):
                data[field] = current_val.replace(rule["find"], rule.get("replace", ""))

        if len(previews) < preview_limit:
            previews.append(
                {
                    "source_id": obj.id,
                    "before": before_snapshot,
                    "after": {
                        "search_version": data["search_version"],
                        "c_version": data["c_version"],
                        "project_name": data["project_name"],
                        "whitebox_rule_set_id": data["whitebox_rule_set_id"],
                    },
                }
            )
        if not dry_run:
            clones.append(CodeQualityProjectInfo(**data))

    created_count = 0
    if not dry_run and clones:
        with transaction.atomic():
            for idx in range(0, len(clones), BULK_BATCH_SIZE):
                batch = clones[idx : idx + BULK_BATCH_SIZE]
                CodeQualityProjectInfo.objects.bulk_create(batch, batch_size=BULK_BATCH_SIZE)
                created_count += len(batch)

    return {
        "source_count": source_count,
        "created_count": created_count,
        "previews": previews,
    }


def clone_rules_to_version(
    queryset: QuerySet[RuleBase],
    target_search_version: str,
    replacements: list[dict[str, str]],
    target_rule_set_id: str = "",
    keep_new_flag: bool = True,
    new_rule_expire_override: datetime | None = None,
    dry_run: bool = False,
    preview_limit: int = 20,
) -> dict[str, Any]:
    allowed_set = set(RULE_REPLACEABLE_FIELDS) - {"search_version"}
    valid_rules = [
        rule for rule in replacements if rule.get("field") in allowed_set and rule.get("find")
    ]

    source_count = queryset.count()
    clones: list[RuleBase] = []
    previews: list[dict[str, Any]] = []

    for obj in queryset.iterator(chunk_size=BULK_BATCH_SIZE):
        data: dict[str, Any] = {
            "search_version": target_search_version,
            "whitebox_rule_set_id": target_rule_set_id or obj.whitebox_rule_set_id,
            "rule_name": obj.rule_name,
            "sub_rule_name": obj.sub_rule_name,
            "rule_id": obj.rule_id,
            "type": obj.type if keep_new_flag else "",
            "new_rule_expire": (
                new_rule_expire_override
                if (keep_new_flag and obj.type == RuleBase.TYPE_NEW and new_rule_expire_override)
                else (obj.new_rule_expire if keep_new_flag else None)
            ),
        }
        for rule in valid_rules:
            field = rule["field"]
            current_val = data.get(field)
            if isinstance(current_val, str):
                data[field] = current_val.replace(rule["find"], rule.get("replace", ""))

        if len(previews) < preview_limit:
            previews.append(
                {
                    "source_id": obj.auto_id,
                    "before": {
                        "search_version": obj.search_version,
                        "whitebox_rule_set_id": obj.whitebox_rule_set_id,
                        "rule_id": obj.rule_id,
                        "type": obj.type,
                    },
                    "after": {
                        "search_version": data["search_version"],
                        "whitebox_rule_set_id": data["whitebox_rule_set_id"],
                        "rule_id": data["rule_id"],
                        "type": data["type"],
                    },
                }
            )
        if not dry_run:
            clones.append(RuleBase(**data))

    created_count = 0
    if not dry_run and clones:
        with transaction.atomic():
            for idx in range(0, len(clones), BULK_BATCH_SIZE):
                batch = clones[idx : idx + BULK_BATCH_SIZE]
                RuleBase.objects.bulk_create(batch, batch_size=BULK_BATCH_SIZE)
                created_count += len(batch)

    return {
        "source_count": source_count,
        "created_count": created_count,
        "previews": previews,
    }


def cleanup_expired_new_rules(
    dry_run: bool = False,
    now: datetime | None = None,
    search_version: str = "",
) -> dict[str, int]:
    current_time = now or timezone.now()
    qs = RuleBase.objects.filter(
        type=RuleBase.TYPE_NEW,
        new_rule_expire__isnull=False,
        new_rule_expire__lte=current_time,
    )
    if search_version:
        qs = qs.filter(search_version=search_version)
    matched_count = qs.count()
    cleaned_count = 0
    if not dry_run and matched_count > 0:
        cleaned_count = qs.update(type="")
    return {
        "matched_count": matched_count,
        "cleaned_count": cleaned_count,
    }


def extend_rule_expire(
    queryset: QuerySet[RuleBase],
    extend_days: int,
    dry_run: bool = False,
) -> dict[str, int]:
    now = timezone.now()
    delta = timedelta(days=extend_days)
    matched_count = queryset.count()
    if dry_run:
        return {"matched_count": matched_count, "updated_count": 0}

    to_update: list[RuleBase] = []
    for obj in queryset.iterator(chunk_size=BULK_BATCH_SIZE):
        base_time = (
            obj.new_rule_expire if (obj.new_rule_expire and obj.new_rule_expire > now) else now
        )
        obj.type = RuleBase.TYPE_NEW
        obj.new_rule_expire = base_time + delta
        to_update.append(obj)

    updated_count = 0
    if to_update:
        with transaction.atomic():
            for idx in range(0, len(to_update), BULK_BATCH_SIZE):
                batch = to_update[idx : idx + BULK_BATCH_SIZE]
                RuleBase.objects.bulk_update(
                    batch,
                    ["type", "new_rule_expire"],
                    batch_size=BULK_BATCH_SIZE,
                )
                updated_count += len(batch)
    return {"matched_count": matched_count, "updated_count": updated_count}


def export_csv_content(queryset: QuerySet, fields: Sequence[str]) -> str:
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(fields)
    for row in queryset.values_list(*fields).iterator(chunk_size=BULK_BATCH_SIZE):
        formatted = [
            val.isoformat() if isinstance(val, datetime) else ("" if val is None else val)
            for val in row
        ]
        writer.writerow(formatted)
    return buffer.getvalue()


def build_csv_template(fields: Sequence[str], sample_row: Sequence[Any]) -> str:
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(fields)
    writer.writerow(sample_row)
    return buffer.getvalue()


def _decode_csv_file(file_obj) -> csv.DictReader:
    raw_bytes = file_obj.read()
    if isinstance(raw_bytes, bytes):
        text = raw_bytes.decode("utf-8-sig")
    else:
        text = str(raw_bytes).lstrip("\ufeff")
    return csv.DictReader(io.StringIO(text))


def _parse_expire_datetime(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    dt = parse_datetime(text)
    if dt is not None:
        if timezone.is_naive(dt):
            return timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
    d = parse_date(text)
    if d is not None:
        return timezone.make_aware(
            datetime(d.year, d.month, d.day, 23, 59, 59),
            timezone.get_current_timezone(),
        )
    raise ValueError(f"无法解析时间格式: {text}")


def import_projects_from_csv(file_obj) -> dict[str, Any]:
    reader = _decode_csv_file(file_obj)
    group_map = {g.group_name: g.id for g in SummaryGroup.objects.all()}
    group_id_map = {gid: name for name, gid in group_map.items()}

    records: list[CodeQualityProjectInfo] = []
    errors: list[dict[str, Any]] = []
    valid_data_types = {choice[0] for choice in CodeQualityProjectInfo.DATA_TYPE_CHOICES}

    for line_no, row in enumerate(reader, start=2):
        search_version = (row.get("search_version") or "").strip()
        project_name = (row.get("project_name") or "").strip()
        if not search_version or not project_name:
            errors.append({"row": line_no, "error": "search_version 和 project_name 不能为空"})
            continue

        group_name = (row.get("group_name") or "").strip()
        raw_group_id = (row.get("group_id") or "").strip()
        group_id: int | None = None
        if raw_group_id:
            try:
                group_id = int(raw_group_id)
            except ValueError:
                errors.append({"row": line_no, "error": f"group_id 必须为整数: {raw_group_id}"})
                continue
        if group_id is None and group_name in group_map:
            group_id = group_map[group_name]
        elif not group_name and group_id in group_id_map:
            group_name = group_id_map[group_id]

        data_type = (row.get("data_type") or CodeQualityProjectInfo.DATA_TYPE_VERSION).strip()
        if data_type not in valid_data_types:
            errors.append(
                {"row": line_no, "error": f"data_type 仅支持 全量源码级 / 版本级: {data_type}"}
            )
            continue

        raw_code_level = (row.get("code_level") or "1").strip()
        try:
            code_level = int(raw_code_level)
        except ValueError:
            errors.append({"row": line_no, "error": f"code_level 必须为 1 或 2: {raw_code_level}"})
            continue
        if code_level not in (1, 2):
            errors.append({"row": line_no, "error": f"code_level 必须为 1 或 2: {code_level}"})
            continue

        records.append(
            CodeQualityProjectInfo(
                search_version=search_version,
                group_name=group_name,
                group_id=group_id,
                c_version=(row.get("c_version") or "").strip(),
                domain=(row.get("domain") or "Default").strip() or "Default",
                domain_id=(row.get("domain_id") or "").strip(),
                data_type=data_type,
                project_name=project_name,
                project_real_name=(row.get("project_real_name") or "").strip(),
                source_type=(row.get("source_type") or "").strip(),
                lan=(row.get("lan") or "").strip(),
                sub_group=normalize_csv_tokens(row.get("sub_group") or ""),
                code_level=code_level,
                whitebox_rule_set_id=(row.get("whitebox_rule_set_id") or "").strip(),
                support_tools=normalize_csv_tokens(row.get("support_tools") or ""),
            )
        )

    created_count = 0
    if records:
        with transaction.atomic():
            for idx in range(0, len(records), BULK_BATCH_SIZE):
                batch = records[idx : idx + BULK_BATCH_SIZE]
                CodeQualityProjectInfo.objects.bulk_create(batch, batch_size=BULK_BATCH_SIZE)
                created_count += len(batch)

    return {
        "created_count": created_count,
        "error_count": len(errors),
        "errors": errors[:50],
    }


def import_rules_from_csv(file_obj) -> dict[str, Any]:
    reader = _decode_csv_file(file_obj)
    records: list[RuleBase] = []
    errors: list[dict[str, Any]] = []

    for line_no, row in enumerate(reader, start=2):
        search_version = (row.get("search_version") or "").strip()
        whitebox_rule_set_id = (row.get("whitebox_rule_set_id") or "").strip()
        rule_name = (row.get("rule_name") or "").strip()
        rule_id = (row.get("rule_id") or "").strip()
        if not search_version or not whitebox_rule_set_id or not rule_id:
            errors.append(
                {"row": line_no, "error": "search_version、whitebox_rule_set_id、rule_id 不能为空"}
            )
            continue

        rule_type = (row.get("type") or "").strip()
        if rule_type not in ("", RuleBase.TYPE_NEW):
            errors.append({"row": line_no, "error": f"type 仅支持空值或 new: {rule_type}"})
            continue

        try:
            expire_dt = _parse_expire_datetime(row.get("new_rule_expire") or "")
        except ValueError as exc:
            errors.append({"row": line_no, "error": str(exc)})
            continue

        records.append(
            RuleBase(
                search_version=search_version,
                whitebox_rule_set_id=whitebox_rule_set_id,
                rule_name=rule_name or rule_id,
                sub_rule_name=(row.get("sub_rule_name") or "").strip(),
                rule_id=rule_id,
                type=rule_type,
                new_rule_expire=expire_dt,
            )
        )

    created_count = 0
    if records:
        with transaction.atomic():
            for idx in range(0, len(records), BULK_BATCH_SIZE):
                batch = records[idx : idx + BULK_BATCH_SIZE]
                RuleBase.objects.bulk_create(batch, batch_size=BULK_BATCH_SIZE)
                created_count += len(batch)

    return {
        "created_count": created_count,
        "error_count": len(errors),
        "errors": errors[:50],
    }
