import base64
import logging
from io import BytesIO
from typing import List, Optional

import boto3
from fastapi import HTTPException, status
from PIL import Image, ImageFilter, ImageOps

from app.core.config import Settings
from app.modules.aasra.services.cases import epoch

logger = logging.getLogger("saathi.aasra.privacy")

MAX_BYTES = 5 * 1024 * 1024
MAX_STORED_BYTES = 300 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MEDIA_TTL_SECONDS = 86400
FACE_PAD = 0.2


def _jpeg(img: Image.Image) -> bytes:
    out = BytesIO()
    img.save(out, "JPEG", quality=60)
    return out.getvalue()


def _checked(jpeg: bytes) -> bytes:
    if len(jpeg) > MAX_STORED_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Photo is too detailed to store; please retake it.")
    return jpeg


def _detect_faces(settings: Settings, img: Image.Image) -> Optional[List[dict]]:
    if not settings.aasra_media_bucket:
        return None
    try:
        resp = boto3.client("rekognition", region_name=settings.aws_region).detect_faces(Image={"Bytes": _jpeg(img)})
        return [face["BoundingBox"] for face in resp["FaceDetails"]]
    except Exception as exc:
        logger.warning("Rekognition failed, blurring whole image: %s", exc)
        return None


def blur(settings: Settings, data: bytes) -> bytes:
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Photo must be 5 MB or smaller.")
    try:
        img = Image.open(BytesIO(data))
        if img.format not in ALLOWED_FORMATS:
            raise ValueError(img.format)
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Photo must be a JPG, PNG or WebP image.")
    img.thumbnail((640, 640))

    faces = _detect_faces(settings, img)
    if faces is None:
        return _checked(_jpeg(img.filter(ImageFilter.GaussianBlur(radius=max(img.size) / 20))))
    width, height = img.size
    for box in faces:
        pad_w, pad_h = box["Width"] * FACE_PAD, box["Height"] * FACE_PAD
        area = (
            max(0, int((box["Left"] - pad_w) * width)),
            max(0, int((box["Top"] - pad_h) * height)),
            min(width, int((box["Left"] + box["Width"] + pad_w) * width)),
            min(height, int((box["Top"] + box["Height"] + pad_h) * height)),
        )
        if area[2] > area[0] and area[3] > area[1]:
            img.paste(img.crop(area).filter(ImageFilter.GaussianBlur(radius=max(area[2] - area[0], 8) / 3)), area)
    return _checked(_jpeg(img))


def store(settings: Settings, table, case_id: str, jpeg: bytes) -> str:
    if settings.aasra_media_bucket:
        key = f"aasra/blurred/{case_id}.jpg"
        boto3.client("s3", region_name=settings.aws_region).put_object(
            Bucket=settings.aasra_media_bucket, Key=key, Body=jpeg, ContentType="image/jpeg"
        )
        return key
    table.put_item(Item={"PK": f"AASRA_CASE#{case_id}", "SK": "MEDIA", "data": jpeg, "ttl": epoch() + MEDIA_TTL_SECONDS})
    return f"local:{case_id}"


def load(settings: Settings, table, case: dict) -> Optional[bytes]:
    key = case.get("media_key")
    if not key:
        return None
    if settings.aasra_media_bucket:
        return boto3.client("s3", region_name=settings.aws_region).get_object(Bucket=settings.aasra_media_bucket, Key=key)["Body"].read()
    item = table.get_item(Key={"PK": f"AASRA_CASE#{case['case_id']}", "SK": "MEDIA"}).get("Item")
    return item["data"].value if item and int(item["ttl"]) > epoch() else None


def url(settings: Settings, table, case: dict) -> Optional[str]:
    if not case.get("media_key"):
        return None
    if settings.aasra_media_bucket:
        return boto3.client("s3", region_name=settings.aws_region).generate_presigned_url(
            "get_object", Params={"Bucket": settings.aasra_media_bucket, "Key": case["media_key"]}, ExpiresIn=300
        )
    data = load(settings, table, case)
    return f"data:image/jpeg;base64,{base64.b64encode(data).decode()}" if data else None
