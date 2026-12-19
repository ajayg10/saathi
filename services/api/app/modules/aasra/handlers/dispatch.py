import logging
from typing import Any, Dict

from fastapi import HTTPException

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.dynamodb import get_table
from app.modules.aasra.services import dispatch
from app.modules.aasra.services.cases import epoch, get_case

logger = logging.getLogger("saathi.handlers.aasra")

STEPS = {
    "triage": dispatch.run_triage,
    "match": dispatch.reserve,
    "reassign": dispatch.release_and_reassign,
    "pickup_timeout": dispatch.pickup_timeout,
    "recheck": dispatch.recheck_due,
}


def handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)
    table = get_table(settings)
    case_id, step = event["case_id"], event["step"]
    if step == "store_token":
        table.put_item(Item={"PK": f"AASRA_TOKEN#{case_id}", "SK": event["wait"], "token": event["task_token"], "ttl": epoch() + 86400})
        return {}
    try:
        STEPS[step](table, settings, case_id)
    except HTTPException as exc:
        logger.info("Aasra step %s skipped for %s: %s", step, case_id, exc.detail)
    return {
        "case_id": case_id,
        "status": get_case(table, case_id)["status"],
        "ack_timeout": int(event.get("ack_timeout") or settings.aasra_ack_timeout_seconds),
    }
