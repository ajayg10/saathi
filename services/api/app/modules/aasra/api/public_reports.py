from typing import List, Literal

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile, status

from app.core.config import Settings, get_settings
from app.db.dynamodb import get_table
from app.modules.aasra.services import intake
from app.modules.aasra.services.cases import get_case, get_shelter
from app.modules.aasra.services.privacy import MAX_BYTES

router = APIRouter(prefix="/aasra", tags=["Aasra public"])

NEEDS = {"elderly", "child", "woman", "injured"}
STAGES = ["RECEIVED", "TEAM_ASSIGNED", "PICKED_UP", "SAFE"]
STAGE_OF = {"ASSIGNED": "TEAM_ASSIGNED", "ACCEPTED": "TEAM_ASSIGNED", "PICKED_UP": "PICKED_UP", "SHELTERED": "SAFE",
            "NOT_FOUND": "CLOSED", "DECLINED": "CLOSED", "RECHECK_DUE": "CLOSED", "CLOSED": "CLOSED"}
OUTCOME_OF = {"DECLINED": "DECLINED", "RECHECK_DUE": "DECLINED", "NOT_FOUND": "NOT_FOUND", "CLOSED": "CLOSED",
              "NO_CAPACITY": "ESCALATED", "NO_VAN": "ESCALATED", "ESCALATED": "ESCALATED"}
MESSAGES = {
    "RECEIVED": ("We have your report. A coordinator is arranging help.", "आपकी सूचना मिल गई है। समन्वयक मदद की व्यवस्था कर रहे हैं।"),
    "TEAM_ASSIGNED": ("A rescue team is on the way.", "बचाव टीम रास्ते में है।"),
    "PICKED_UP": ("The team has picked the person up.", "टीम ने व्यक्ति को साथ ले लिया है।"),
    "SAFE": ("The person is safe at a shelter. Thank you for reporting.", "व्यक्ति शेल्टर में सुरक्षित है। सूचना देने के लिए धन्यवाद।"),
    "NOT_FOUND": ("The team reached the spot but could not find the person. Thank you for reporting.", "टीम मौके पर पहुंची पर व्यक्ति नहीं मिला। सूचना देने के लिए धन्यवाद।"),
    "DECLINED": ("The person did not want to go to a shelter. The team gave a blanket and will check again.", "व्यक्ति शेल्टर नहीं जाना चाहते थे। टीम ने कंबल दिया और फिर से देखने आएगी।"),
    "CLOSED": ("This report has been closed by a coordinator. Thank you.", "समन्वयक ने यह सूचना बंद कर दी है। धन्यवाद।"),
}


@router.post("/reports", status_code=status.HTTP_201_CREATED)
def create_report(
    request: Request,
    lat: float = Form(..., ge=-90, le=90),
    lon: float = Form(..., ge=-180, le=180),
    note: str = Form(default="", max_length=500),
    language: Literal["en", "hi"] = Form(default="en"),
    needs: List[str] = Form(default=[]),
    photo: UploadFile | None = File(default=None),
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=100),
    settings: Settings = Depends(get_settings),
) -> dict:
    forwarded = request.headers.get("x-forwarded-for", "")
    intake.check_rate(forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown"), settings.aasra_rate_limit)
    data = photo.file.read(MAX_BYTES + 1) if photo and photo.filename else None
    return intake.create_report(
        get_table(settings), settings, idempotency_key=idempotency_key, lat=lat, lon=lon, note=note.strip(),
        language=language, needs=sorted(set(needs) & NEEDS), photo=data,
    )


@router.get("/r/{reporter_token}")
def reporter_status(reporter_token: str, settings: Settings = Depends(get_settings)) -> dict:
    table = get_table(settings)
    link = table.get_item(Key={"PK": f"AASRA_REPORTER#{reporter_token}", "SK": "META"}).get("Item")
    if not link:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found.")
    case = get_case(table, link["case_id"])
    stage = STAGE_OF.get(case["status"], "RECEIVED")
    message = MESSAGES["DECLINED" if case["status"] == "RECHECK_DUE" else case["status"] if stage == "CLOSED" else stage]
    shelter = get_shelter(table, case["shelter_id"]) if stage == "SAFE" and case.get("shelter_id") else None
    return {
        "stage": stage,
        "stages": STAGES,
        "outcome": OUTCOME_OF.get(case["status"]),
        "message_en": message[0],
        "message_hi": message[1],
        "shelter_name": shelter and shelter["name"],
        "created_at": case["created_at"],
        "updated_at": case["updated_at"],
        "simulated": case.get("simulated", False),
    }
