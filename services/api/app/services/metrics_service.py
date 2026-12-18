"""CloudWatch custom metrics publisher with structured local logging."""

import logging
from typing import Optional

import boto3

from app.core.config import Settings

logger = logging.getLogger("saathi.metrics")


def emit_metric(
    settings: Settings,
    *,
    metric_name: str,
    value: float = 1.0,
    unit: str = "Count",
    incident_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> None:
    """Emit a CloudWatch metric in AWS or log structured metric locally."""
    extra = {"incident_id": incident_id, "session_id": session_id}
    logger.info("Metric %s=%s (%s)", metric_name, value, unit, extra=extra)

    if settings.app_env.lower() == "development" and not settings.websocket_api_endpoint:
        # Skip remote CloudWatch API calls in local dev unless deployed
        return

    try:
        cw = boto3.client("cloudwatch", region_name=settings.aws_region)
        cw.put_metric_data(
            Namespace=settings.metrics_namespace,
            MetricData=[
                {
                    "MetricName": metric_name,
                    "Value": value,
                    "Unit": unit,
                }
            ],
        )
    except Exception as exc:
        logger.warning("Failed to publish CloudWatch metric %s: %s", metric_name, exc)
