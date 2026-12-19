"""AWS EventBridge Scheduler integration for profile check-in schedules."""

import json
import logging
from typing import List

import boto3
from botocore.exceptions import ClientError

from app.core.config import Settings
from app.modules.saathi.schemas.checkin import DayOfWeek

logger = logging.getLogger("saathi.scheduler")

_CRON_DAY_MAP = {
    DayOfWeek.MON: "MON",
    DayOfWeek.TUE: "TUE",
    DayOfWeek.WED: "WED",
    DayOfWeek.THU: "THU",
    DayOfWeek.FRI: "FRI",
    DayOfWeek.SAT: "SAT",
    DayOfWeek.SUN: "SUN",
}


def build_cron_expressions(
    preferred_times: List[str], days_of_week: List[DayOfWeek]
) -> List[str]:
    """Build EventBridge Scheduler cron expressions for configured times and days."""
    if not preferred_times or not days_of_week:
        return []
    days_expr = ",".join(_CRON_DAY_MAP[d] for d in days_of_week)
    expressions: List[str] = []
    for time_str in preferred_times:
        hour_str, minute_str = time_str.split(":")
        hour = int(hour_str)
        minute = int(minute_str)
        expressions.append(f"cron({minute} {hour} ? * {days_expr} *)")
    return expressions


def _schedule_name(profile_id: str, slot_index: int, env: str) -> str:
    return f"saathi-{env}-checkin-{profile_id[:16]}-{slot_index}"


def sync_profile_schedules(
    settings: Settings,
    *,
    profile_id: str,
    timezone: str,
    preferred_times: List[str],
    days_of_week: List[DayOfWeek],
    enabled: bool,
    profile_active: bool,
    consent_granted: bool,
) -> str:
    """Create, update, or disable EventBridge Scheduler schedules for a profile.

    Returns a sync status string: 'synced', 'disabled', or 'local_skipped'.
    """
    if not settings.scheduler_target_lambda_arn or not settings.scheduler_role_arn:
        logger.info(
            "EventBridge Scheduler ARNs not configured; skipping remote schedule sync",
            extra={"profile_id": profile_id},
        )
        return "local_skipped"

    client = boto3.client("scheduler", region_name=settings.aws_region)
    should_enable = enabled and profile_active and consent_granted
    expressions = build_cron_expressions(preferred_times, days_of_week)

    # Clean up unused slots up to max 6 preferred_times
    max_slots = 6
    for idx in range(max_slots):
        name = _schedule_name(profile_id, idx, settings.app_env)
        if should_enable and idx < len(expressions):
            payload = {
                "source": "saathi.eventbridge.scheduler",
                "profile_id": profile_id,
                "scheduled_time": preferred_times[idx],
                "slot_index": idx,
            }
            kwargs = {
                "Name": name,
                "GroupName": settings.scheduler_group_name,
                "ScheduleExpression": expressions[idx],
                "ScheduleExpressionTimezone": timezone,
                "FlexibleTimeWindow": {"Mode": "OFF"},
                "State": "ENABLED",
                "Target": {
                    "Arn": settings.scheduler_target_lambda_arn,
                    "RoleArn": settings.scheduler_role_arn,
                    "Input": json.dumps(payload),
                },
            }
            try:
                client.update_schedule(**kwargs)
            except ClientError as exc:
                if exc.response["Error"]["Code"] == "ResourceNotFoundException":
                    client.create_schedule(**kwargs)
                else:
                    raise
        else:
            try:
                client.delete_schedule(
                    Name=name,
                    GroupName=settings.scheduler_group_name,
                )
            except ClientError as exc:
                if exc.response["Error"]["Code"] != "ResourceNotFoundException":
                    raise

    return "synced" if should_enable and expressions else "disabled"
