import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.core.config import Settings
from app.modules.aasra.services import matching, privacy, scoring, triage
from app.modules.aasra.services.cases import (
    ACTIVE, add_event, case_key, cases_with_status, dec, epoch, get_case, get_shelter, get_van, query_gsi, update_case,
)
from app.modules.winter.services.today import get_tonight_low

logger = logging.getLogger("saathi.aasra.dispatch")

MAX_ATTEMPTS = 3
HOLD_TTL_SECONDS = 5400
PICKUP_TIMEOUT_SECONDS = 2700
RECHECK_SECONDS = 7200
IST = timezone(timedelta(hours=5, minutes=30))
CREW_ALLOWED = {
    "ACCEPT": ("ASSIGNED",),
    "PICKED_UP": ("ACCEPTED",),
    "NOT_FOUND": ("ACCEPTED", "PICKED_UP"),
    "DECLINED": ("ACCEPTED", "PICKED_UP"),
    "SHELTERED": ("ACCEPTED", "PICKED_UP"),
}
ESCALATION_TEXT = {
    "NO_CAPACITY": "no compatible shelter bed is free",
    "NO_VAN": "no free van is available",
    "NO_CREW_RESPONSE": f"no crew accepted after {MAX_ATTEMPTS} attempts",
    "PICKUP_TIMEOUT": "pickup was not completed within 45 minutes",
}


def _sfn(settings: Settings):
    return boto3.client("stepfunctions", region_name=settings.aws_region)


def _conflict(exc: ClientError) -> bool:
    return exc.response["Error"]["Code"] in ("TransactionCanceledException", "ConditionalCheckFailedException")


def _hold_items(table, shelter_id: str, case_id: str, *, take: bool, occupy: bool = False) -> list:
    shelter_key = {"PK": f"SHELTER#{shelter_id}", "SK": "META"}
    hold_key = {"PK": f"SHELTER#{shelter_id}", "SK": f"HOLD#{case_id}"}
    if take:
        return [
            {"Update": {
                "TableName": table.name, "Key": shelter_key,
                "UpdateExpression": "SET held = held + :one, available = available - :one",
                "ConditionExpression": "available > :zero",
                "ExpressionAttributeValues": {":one": 1, ":zero": 0},
            }},
            {"Put": {"TableName": table.name, "Item": {**hold_key, "case_id": case_id, "ttl": epoch() + HOLD_TTL_SECONDS}}},
        ]
    return [
        {"Delete": {"TableName": table.name, "Key": hold_key, "ConditionExpression": "attribute_exists(PK)"}},
        {"Update": {
            "TableName": table.name, "Key": shelter_key,
            "UpdateExpression": "SET held = held - :one, " + ("occupied = occupied + :one" if occupy else "available = available + :one"),
            "ExpressionAttributeValues": {":one": 1},
        }},
    ]


def release(table, case: dict, *, hold: bool = True, occupy: bool = False) -> None:
    if hold and case.get("shelter_id"):
        try:
            table.meta.client.transact_write_items(TransactItems=_hold_items(table, case["shelter_id"], case["case_id"], take=False, occupy=occupy))
        except ClientError as exc:
            if not _conflict(exc):
                raise
    if case.get("van_id"):
        try:
            table.update_item(
                Key={"PK": f"VAN#{case['van_id']}", "SK": "META"},
                UpdateExpression="SET #s = :free, current_case_id = :none",
                ConditionExpression="current_case_id = :cid",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":free": "FREE", ":none": None, ":cid": case["case_id"]},
            )
        except ClientError as exc:
            if not _conflict(exc):
                raise


def escalate(table, settings: Settings, case: dict, reason: str) -> dict:
    new_status = reason if reason in ("NO_CAPACITY", "NO_VAN") else "ESCALATED"
    case = update_case(table, case, expect=ACTIVE, status=new_status, escalation_reason=reason, deadline_at=None)
    release(table, case)
    case = update_case(table, case, shelter_id=None, van_id=None)
    add_event(table, settings, case, "ESCALATED", f"Coordinator needed: {ESCALATION_TEXT[reason]}.")
    return case


def _assign(table, settings: Settings, case: dict, *, with_shelter: bool) -> dict:
    lat, lon = float(case["lat"]), float(case["lon"])
    for _ in range(MAX_ATTEMPTS):
        shelter = None
        if with_shelter:
            shelters = matching.rank_shelters(settings, query_gsi(table, "AASRA_SHELTER"), lat, lon, case.get("cues", []))
            if not shelters:
                return escalate(table, settings, case, "NO_CAPACITY")
            shelter = shelters[0][1]
        vans = matching.rank_vans(settings, query_gsi(table, "AASRA_VAN"), lat, lon, case.get("tried_vans", []))
        if not vans:
            return escalate(table, settings, case, "NO_VAN")
        van = vans[0][1]

        sets = "#s = :assigned, GSI1PK = :pk, van_id = :van, deadline_at = :deadline, tried_vans = list_append(tried_vans, :tried), updated_at = :now"
        values = {
            ":assigned": "ASSIGNED", ":pk": "AASRA_STATUS#ASSIGNED", ":van": van["van_id"], ":tried": [van["van_id"]],
            ":deadline": epoch() + settings.aasra_ack_timeout_seconds, ":now": datetime.now(timezone.utc).isoformat(),
            ":from": case["status"],
        }
        if shelter:
            sets += ", shelter_id = :shelter"
            values[":shelter"] = shelter["shelter_id"]
        items = [
            {"Update": {
                "TableName": table.name, "Key": {"PK": f"VAN#{van['van_id']}", "SK": "META"},
                "UpdateExpression": "SET #s = :assigned, current_case_id = :cid",
                "ConditionExpression": "#s = :free",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": {":assigned": "ASSIGNED", ":cid": case["case_id"], ":free": "FREE"},
            }},
            {"Update": {
                "TableName": table.name, "Key": case_key(case["case_id"]),
                "UpdateExpression": "SET " + sets,
                "ConditionExpression": "#s = :from",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": values,
            }},
        ]
        if shelter:
            items += _hold_items(table, shelter["shelter_id"], case["case_id"], take=True)
        try:
            table.meta.client.transact_write_items(TransactItems=items)
        except ClientError as exc:
            if _conflict(exc):
                case = get_case(table, case["case_id"])
                continue
            raise
        case = get_case(table, case["case_id"])
        bed = (shelter or get_shelter(table, case["shelter_id"]) or {}).get("name", "a shelter")
        add_event(table, settings, case, "ASSIGNED", f"{van['name']} assigned (attempt {case['attempt']}); bed held at {bed}.")
        add_event(table, settings, case, "CREW_NOTIFIED", f"Job link sent to {van['name']} crew (simulated).")
        return case
    return escalate(table, settings, case, "NO_CAPACITY" if with_shelter else "NO_VAN")


def run_triage(table, settings: Settings, case_id: str) -> dict:
    case = get_case(table, case_id)
    result = triage.triage(settings, case.get("note", ""), case.get("needs", []), privacy.load(settings, table, case))
    low = get_tonight_low(float(case["lat"]), float(case["lon"]))
    priority, reasons = scoring.score(result["cues"], low, datetime.now(IST).hour)
    case = update_case(
        table, case, expect=["RECEIVED"], status="TRIAGED", priority=priority, reasons=reasons, cues=result["cues"],
        summary_en=result["summary_en"], summary_hi=result["summary_hi"], confidence=dec(result["confidence"]),
        triage_source=result["triage_source"], tonight_low=dec(low),
    )
    source = "AI" if result["triage_source"] == "ai" else "rules"
    add_event(table, settings, case, "TRIAGED", f"Priority {priority} ({source} triage).")
    return case


def reserve(table, settings: Settings, case_id: str) -> dict:
    return _assign(table, settings, get_case(table, case_id), with_shelter=True)


def start(table, settings: Settings, case: dict) -> dict:
    if settings.aasra_state_machine_arn:
        execution = _sfn(settings).start_execution(
            stateMachineArn=settings.aasra_state_machine_arn,
            name=case["case_id"],
            input=json.dumps({"case_id": case["case_id"], "ack_timeout": settings.aasra_ack_timeout_seconds}),
        )
        return update_case(table, case, execution_arn=execution["executionArn"])
    run_triage(table, settings, case["case_id"])
    return reserve(table, settings, case["case_id"])


def release_and_reassign(table, settings: Settings, case_id: str) -> dict:
    case = get_case(table, case_id)
    if case["status"] != "ASSIGNED":
        return case
    van = get_van(table, case["van_id"]) or {"name": "The van"}
    release(table, case, hold=False)
    add_event(table, settings, case, "ACK_TIMEOUT", f"{van['name']} did not accept in time.")
    attempt = int(case["attempt"]) + 1
    if attempt > MAX_ATTEMPTS:
        return escalate(table, settings, case, "NO_CREW_RESPONSE")
    case = update_case(table, case, expect=["ASSIGNED"], attempt=attempt, van_id=None)
    return _assign(table, settings, case, with_shelter=False)


def pickup_timeout(table, settings: Settings, case_id: str) -> dict:
    case = get_case(table, case_id)
    return escalate(table, settings, case, "PICKUP_TIMEOUT") if case["status"] in ("ACCEPTED", "PICKED_UP") else case


def recheck_due(table, settings: Settings, case_id: str) -> dict:
    case = update_case(table, get_case(table, case_id), expect=["DECLINED"], status="RECHECK_DUE", deadline_at=None)
    add_event(table, settings, case, "RECHECK_DUE", "Re-check due: 2 hours since the blanket was given. Please visit again.")
    return case


def _token(table, case_id: str, wait: str) -> Optional[str]:
    key = {"PK": f"AASRA_TOKEN#{case_id}", "SK": wait}
    item = table.get_item(Key=key).get("Item")
    if item:
        table.delete_item(Key=key)
    return item and item["token"]


def _resume(table, settings: Settings, case_id: str, wait: str, action: str) -> None:
    if not settings.aasra_state_machine_arn:
        return
    token = _token(table, case_id, wait)
    if token:
        try:
            _sfn(settings).send_task_success(taskToken=token, output=json.dumps({"action": action}))
        except ClientError as exc:
            logger.warning("SendTaskSuccess failed for %s: %s", case_id, exc)


def van_by_token(table, crew_token: str) -> dict:
    item = table.get_item(Key={"PK": f"AASRA_CREW#{crew_token}", "SK": "META"}).get("Item")
    van = item and get_van(table, item["van_id"])
    if not van:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown crew link.")
    return van


def crew_respond(table, settings: Settings, crew_token: str, action: str) -> dict:
    van = van_by_token(table, crew_token)
    if not van.get("current_case_id"):
        raise HTTPException(status.HTTP_409_CONFLICT, "No active job for this van.")
    case = get_case(table, van["current_case_id"])
    allowed = CREW_ALLOWED[action]
    if case["status"] not in allowed:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot mark {action} while the case is {case['status']}.")

    if action == "ACCEPT":
        case = update_case(table, case, expect=allowed, status="ACCEPTED", deadline_at=epoch() + PICKUP_TIMEOUT_SECONDS)
        add_event(table, settings, case, "ACCEPTED", f"{van['name']} accepted the job.")
        _resume(table, settings, case["case_id"], "ack", action)
    elif action == "PICKED_UP":
        case = update_case(table, case, expect=allowed, status="PICKED_UP")
        add_event(table, settings, case, "PICKED_UP", "Person picked up.")
    elif action == "SHELTERED":
        case = update_case(table, case, expect=allowed, status="SHELTERED", deadline_at=None)
        release(table, case, occupy=True)
        bed = (get_shelter(table, case["shelter_id"]) or {}).get("name", "the shelter")
        add_event(table, settings, case, "SHELTERED", f"Safe at {bed}. Reporter notified on the status page.")
        _resume(table, settings, case["case_id"], "pickup", action)
    elif action == "NOT_FOUND":
        case = update_case(table, case, expect=allowed, status="NOT_FOUND", deadline_at=None)
        release(table, case)
        case = update_case(table, case, shelter_id=None)
        add_event(table, settings, case, "NOT_FOUND", "Crew could not find the person; case closed.")
        _resume(table, settings, case["case_id"], "pickup", action)
    else:
        case = update_case(table, case, expect=allowed, status="DECLINED", deadline_at=epoch() + RECHECK_SECONDS)
        release(table, case)
        case = update_case(table, case, shelter_id=None)
        add_event(table, settings, case, "DECLINED", "Person declined shelter; blanket given. Re-check in 2 hours.")
        _resume(table, settings, case["case_id"], "pickup", action)
    return case


def coordinator_action(table, settings: Settings, case_id: str, action: str, shelter_id: Optional[str], note: Optional[str]) -> dict:
    case = get_case(table, case_id)
    if action == "close":
        case = update_case(table, case, expect=ACTIVE, status="CLOSED", deadline_at=None, close_note=note)
        release(table, case)
        if settings.aasra_state_machine_arn and case.get("execution_arn"):
            try:
                _sfn(settings).stop_execution(executionArn=case["execution_arn"], cause="Closed by coordinator")
            except ClientError as exc:
                logger.warning("StopExecution failed for %s: %s", case_id, exc)
        add_event(table, settings, case, "CLOSED", "Closed by coordinator" + (f": {note}" if note else "."))
        return case

    if action == "reassign":
        if case["status"] == "ASSIGNED":
            if not settings.aasra_state_machine_arn:
                add_event(table, settings, case, "REASSIGN_REQUESTED", "Coordinator asked for a different van.")
                return release_and_reassign(table, settings, case_id)
            token = _token(table, case_id, "ack")
            if not token:
                raise HTTPException(status.HTTP_409_CONFLICT, "Workflow is between steps; try again in a moment.")
            _sfn(settings).send_task_failure(taskToken=token, error="Reassign", cause="Coordinator requested reassignment")
            add_event(table, settings, case, "REASSIGN_REQUESTED", "Coordinator asked for a different van.")
            return case
        if case["status"] not in ("TRIAGED", "NO_CAPACITY", "NO_VAN", "ESCALATED", "RECHECK_DUE"):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot reassign while the case is {case['status']}.")
        case = update_case(table, case, expect=[case["status"]], attempt=1, tried_vans=[])
        add_event(table, settings, case, "REASSIGN_REQUESTED", "Coordinator asked for a new team.")
        if settings.aasra_state_machine_arn:
            execution = _sfn(settings).start_execution(
                stateMachineArn=settings.aasra_state_machine_arn,
                name=f"{case_id}-r{epoch()}",
                input=json.dumps({"case_id": case_id, "resume": True, "ack_timeout": settings.aasra_ack_timeout_seconds}),
            )
            return update_case(table, case, execution_arn=execution["executionArn"])
        return _assign(table, settings, case, with_shelter=True)

    if case["status"] not in ("ASSIGNED", "ACCEPTED", "PICKED_UP") or not case.get("shelter_id"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only cases with a held bed can change shelter.")
    new = get_shelter(table, shelter_id or "")
    if not new or new["shelter_id"] == case["shelter_id"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a different, existing shelter.")
    items = _hold_items(table, case["shelter_id"], case_id, take=False) + _hold_items(table, new["shelter_id"], case_id, take=True)
    items.append({"Update": {
        "TableName": table.name, "Key": case_key(case_id),
        "UpdateExpression": "SET shelter_id = :new",
        "ConditionExpression": "#s = :status AND shelter_id = :old",
        "ExpressionAttributeNames": {"#s": "status"},
        "ExpressionAttributeValues": {":new": new["shelter_id"], ":status": case["status"], ":old": case["shelter_id"]},
    }})
    try:
        table.meta.client.transact_write_items(TransactItems=items)
    except ClientError as exc:
        if _conflict(exc):
            raise HTTPException(status.HTTP_409_CONFLICT, "That shelter is full or the case changed.")
        raise
    case = get_case(table, case_id)
    add_event(table, settings, case, "SHELTER_OVERRIDE", f"Coordinator moved the bed hold to {new['name']}.")
    return case


def tick_deadlines(table, settings: Settings) -> None:
    if settings.aasra_state_machine_arn:
        return
    now = epoch()
    for case in cases_with_status(table, ("ASSIGNED", "ACCEPTED", "PICKED_UP", "DECLINED")):
        if case.get("deadline_at") is None or int(case["deadline_at"]) > now:
            continue
        try:
            if case["status"] == "ASSIGNED":
                release_and_reassign(table, settings, case["case_id"])
            elif case["status"] == "DECLINED":
                recheck_due(table, settings, case["case_id"])
            else:
                pickup_timeout(table, settings, case["case_id"])
        except HTTPException:
            continue
