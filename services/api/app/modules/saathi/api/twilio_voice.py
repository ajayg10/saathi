import hmac
import logging
from typing import Dict
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings, resolve_public_api_base_url
from app.core.security import AuthenticatedUser, UserRole
from app.db.dynamodb import get_table
from app.modules.saathi.services import incident_service
from app.shared.providers.voice import build_alert_twiml, call_proof, valid_twilio_signature

router = APIRouter(prefix="/voice/twilio", tags=["Twilio voice"])
logger = logging.getLogger("saathi.twilio")

THANKS = (
    '<Response><Say language="hi-IN" voice="Polly.Aditi">धन्यवाद। परिवार को बता दिया गया है।</Say>'
    '<Say language="en-IN" voice="Polly.Raveena">Thank you. Saathi has marked you as responding.</Say></Response>'
)
GOODBYE = '<Response><Say language="en-IN" voice="Polly.Raveena">Goodbye.</Say></Response>'
UNANSWERED = {"no-answer", "busy", "failed", "canceled"}


async def _verified_form(request: Request, settings: Settings, incident_id: str, contact_id: str, proof: str) -> Dict[str, str]:
    raw = (await request.body()).decode()
    form = dict(parse_qsl(raw, keep_blank_values=True))
    base_url = (resolve_public_api_base_url(settings) or str(request.base_url)).rstrip("/")
    url = f"{base_url}{request.url.path}"
    if request.url.query:
        url += f"?{request.url.query}"
    if valid_twilio_signature(settings.twilio_auth_token, url, form, request.headers.get("X-Twilio-Signature")):
        return form
    if not hmac.compare_digest(proof, call_proof(settings.twilio_auth_token, incident_id, contact_id)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid Twilio signature.")
    logger.info("Twilio signature did not match %s; accepted by per-call proof", request.url.path.rsplit("/", 1)[0])
    return form


def _contact_name(item: dict, contact_id: str) -> str:
    return next((c["name"] for c in item.get("approved_contacts_snapshot") or [] if c["contact_id"] == contact_id), "Family contact")


@router.post("/twiml/{incident_id}/{contact_id}/{proof}")
async def twiml(request: Request, incident_id: str, contact_id: str, proof: str, settings: Settings = Depends(get_settings)) -> Response:
    await _verified_form(request, settings, incident_id, contact_id, proof)
    item = incident_service.record_phone_event(get_table(settings), settings, incident_id, "CALL_ANSWERED", "Phone call answered.")
    base_url = (resolve_public_api_base_url(settings) or str(request.base_url)).rstrip("/")
    gather_url = f"{base_url}/api/v1/voice/twilio/gather/{incident_id}/{contact_id}/{proof}"
    return Response(build_alert_twiml(item["profile_name"], item["trigger_type"], gather_url), media_type="application/xml")


@router.post("/gather/{incident_id}/{contact_id}/{proof}")
async def gather(request: Request, incident_id: str, contact_id: str, proof: str, settings: Settings = Depends(get_settings)) -> Response:
    form = await _verified_form(request, settings, incident_id, contact_id, proof)
    if form.get("Digits") != "1":
        return Response(GOODBYE, media_type="application/xml")
    table = get_table(settings)
    item = incident_service.record_phone_event(table, settings, incident_id, "CALL_PRESSED_1", "Family member pressed 1 on the phone call.")
    caller = AuthenticatedUser(sub=item["owner_id"], email=f"{_contact_name(item, contact_id)} (phone, pressed 1)", role=UserRole.FAMILY)
    try:
        incident_service.acknowledge_incident(table, settings, caller, incident_id, "Acknowledged by pressing 1 on the Saathi call.")
    except HTTPException:
        return Response(GOODBYE, media_type="application/xml")
    return Response(THANKS, media_type="application/xml")


@router.post("/status/{incident_id}/{contact_id}/{proof}")
async def call_status(request: Request, incident_id: str, contact_id: str, proof: str, settings: Settings = Depends(get_settings)) -> Response:
    form = await _verified_form(request, settings, incident_id, contact_id, proof)
    table = get_table(settings)
    state = form.get("CallStatus", "")
    if state in UNANSWERED:
        incident_service.record_phone_event(table, settings, incident_id, "CALL_NOT_ANSWERED", f"Phone call not answered ({state}); escalation continues on timeout.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
