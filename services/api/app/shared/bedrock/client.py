import json
import re
from typing import Any, Dict, List, Optional

import boto3
from botocore.config import Config

from app.core.config import Settings


def converse_json(
    settings: Settings,
    system: str,
    content: List[Dict[str, Any]],
    max_tokens: int = 350,
    timeout: Optional[int] = None,
) -> dict:
    config = Config(connect_timeout=timeout, read_timeout=timeout, retries={"max_attempts": 1}) if timeout else None
    client = boto3.client("bedrock-runtime", region_name=settings.bedrock_region, config=config)
    response = client.converse(
        modelId=settings.bedrock_model_id,
        system=[{"text": system}],
        messages=[{"role": "user", "content": content}],
        inferenceConfig={"temperature": 0.0, "maxTokens": max_tokens},
    )
    raw = response["output"]["message"]["content"][0]["text"].strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL)
    return json.loads(raw)
