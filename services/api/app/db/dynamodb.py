"""DynamoDB client and single-table repository helpers."""

import base64
import json
import logging
from functools import lru_cache
from typing import Any, Dict, Optional, Tuple

import boto3
from botocore.exceptions import ClientError

from app.core.config import Settings, get_settings

logger = logging.getLogger("saathi.db")


@lru_cache
def _get_dynamodb_resource(region: str, endpoint_url: Optional[str]):
    kwargs: Dict[str, Any] = {"region_name": region}
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
        # DynamoDB Local requires dummy credentials if none are set in env
        kwargs.setdefault("aws_access_key_id", "local")
        kwargs.setdefault("aws_secret_access_key", "local")
    return boto3.resource("dynamodb", **kwargs)


def ensure_local_table_exists(settings: Settings) -> None:
    """Create the DynamoDB table automatically when using a local endpoint."""
    if not settings.dynamodb_endpoint_url:
        return

    ddb = _get_dynamodb_resource(settings.aws_region, settings.dynamodb_endpoint_url)
    client = ddb.meta.client
    try:
        client.describe_table(TableName=settings.dynamodb_table_name)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise
        logger.info(
            "Creating local DynamoDB table",
            extra={"table_name": settings.dynamodb_table_name},
        )
        client.create_table(
            TableName=settings.dynamodb_table_name,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "GSI1PK", "AttributeType": "S"},
                {"AttributeName": "GSI1SK", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )


def get_table(settings: Settings):
    """Return the configured DynamoDB Table resource."""
    ddb = _get_dynamodb_resource(settings.aws_region, settings.dynamodb_endpoint_url)
    return ddb.Table(settings.dynamodb_table_name)


def encode_cursor(last_evaluated_key: Optional[Dict[str, Any]]) -> Optional[str]:
    """Encode DynamoDB LastEvaluatedKey as an opaque URL-safe cursor."""
    if not last_evaluated_key:
        return None
    raw = json.dumps(last_evaluated_key, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: Optional[str]) -> Optional[Dict[str, Any]]:
    """Decode an opaque pagination cursor into a DynamoDB ExclusiveStartKey."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        return data
    except Exception:
        return None


def query_paginated(
    table,
    *,
    limit: int = 20,
    cursor: Optional[str] = None,
    **query_kwargs: Any,
) -> Tuple[list[Dict[str, Any]], Optional[str]]:
    """Execute a paginated DynamoDB Query and return (items, next_cursor)."""
    params = dict(query_kwargs)
    params["Limit"] = limit
    exclusive_key = decode_cursor(cursor)
    if exclusive_key:
        params["ExclusiveStartKey"] = exclusive_key

    response = table.query(**params)
    items = response.get("Items", [])
    next_cursor = encode_cursor(response.get("LastEvaluatedKey"))
    return items, next_cursor
