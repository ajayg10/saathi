"""AWS Lambda handlers for Step Functions emergency escalation workflow."""

import logging
from typing import Any, Dict

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.incident import IncidentState
from app.modules.saathi.services import incident_service

logger = logging.getLogger("saathi.handlers.emergency")


def contact_and_wait_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Step Functions waitForTaskToken task: contact current priority & await ack."""
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)

    incident_id = event["incident_id"]
    contact_index = int(event.get("contact_index", 0))
    task_token = event["task_token"]

    table = get_table(settings)
    item = incident_service.contact_emergency_recipient(
        table,
        settings,
        incident_id=incident_id,
        contact_index=contact_index,
        task_token=task_token,
    )
    return {
        "incident_id": incident_id,
        "contact_index": contact_index,
        "state": item["state"],
    }


def advance_contact_index_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Increment contact_index before escalating to secondary/next contact."""
    updated = dict(event)
    updated["contact_index"] = int(event.get("contact_index", 0)) + 1
    return updated


def mark_manual_review_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Step Functions fallback when all contacts fail or exhaust without ack."""
    settings = get_settings()
    incident_id = event["incident_id"]
    table = get_table(settings)

    item = incident_service._get_incident_item(table, incident_id)
    if item["state"] in (
        IncidentState.ACKNOWLEDGED.value,
        IncidentState.RESOLVED.value,
        IncidentState.CANCELLED.value,
    ):
        return {"incident_id": incident_id, "state": item["state"]}

    item["state"] = IncidentState.FAILED_REQUIRING_MANUAL_REVIEW.value
    item["task_token"] = None
    item["updated_at"] = incident_service._now_iso()
    incident_service._append_timeline(
        item,
        state=IncidentState.FAILED_REQUIRING_MANUAL_REVIEW,
        action="MANUAL_REVIEW_REQUIRED",
        detail="Escalation exhausted or failed; manual caregiver review required.",
    )
    incident_service._save_incident(table, item)
    incident_service._send_to_dlq(
        settings,
        {"incident_id": incident_id, "reason": "step_functions_exhausted"},
    )
    return {"incident_id": incident_id, "state": item["state"]}
