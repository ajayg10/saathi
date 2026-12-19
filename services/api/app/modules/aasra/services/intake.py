import secrets
import time
import uuid
from collections import defaultdict, deque
from typing import List, Optional

from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.core.config import Settings
from app.modules.aasra.services import dispatch, privacy
from app.modules.aasra.services.cases import add_event, dec, epoch, get_case, now_iso, queue_sk

RATE_WINDOW_SECONDS = 600
IDEMPOTENCY_TTL_SECONDS = 172800
_recent: dict[str, deque] = defaultdict(deque)


def check_rate(ip: str, limit: int) -> None:
    now = time.time()
    hits = _recent[ip]
    while hits and hits[0] < now - RATE_WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many reports from this device. Please wait a few minutes.")
    hits.append(now)


def create_report(
    table, settings: Settings, *, idempotency_key: str, lat: float, lon: float, note: str, language: str,
    needs: List[str], photo: Optional[bytes],
) -> dict:
    blurred = privacy.blur(settings, photo) if photo else None
    case_id = str(uuid.uuid4())
    idem_key = {"PK": f"IDEMP#AASRA#{idempotency_key}", "SK": "META"}
    try:
        table.put_item(
            Item={**idem_key, "case_id": case_id, "ttl": epoch() + IDEMPOTENCY_TTL_SECONDS},
            ConditionExpression="attribute_not_exists(PK)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        existing = get_case(table, table.get_item(Key=idem_key)["Item"]["case_id"])
        return {"case_id": existing["case_id"], "reporter_token": existing["reporter_token"], "status": existing["status"]}

    now = now_iso()
    token = secrets.token_urlsafe(18)
    case = {
        "PK": f"AASRA_CASE#{case_id}", "SK": "META",
        "GSI1PK": "AASRA_STATUS#RECEIVED", "GSI1SK": queue_sk(0, now),
        "entity_type": "AASRA_CASE", "case_id": case_id, "status": "RECEIVED", "priority": 0,
        "cues": [], "reasons": [], "lat": dec(lat), "lon": dec(lon), "note": note, "language": language, "needs": needs,
        "media_key": privacy.store(settings, table, case_id, blurred) if blurred else None,
        "reporter_token": token, "shelter_id": None, "van_id": None, "attempt": 1, "tried_vans": [],
        "deadline_at": None, "execution_arn": None, "simulated": settings.demo_enabled,
        "created_at": now, "updated_at": now,
    }
    table.put_item(Item=case)
    table.put_item(Item={"PK": f"AASRA_REPORTER#{token}", "SK": "META", "case_id": case_id})
    add_event(table, settings, case, "RECEIVED", "Report received" + (" with a blurred photo." if blurred else "."))
    case = dispatch.start(table, settings, case)
    return {"case_id": case_id, "reporter_token": token, "status": case["status"]}
