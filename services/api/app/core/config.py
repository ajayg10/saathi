"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Annotated, List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for the SAATHI FastAPI service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="SAATHI", description="Service display name")
    app_env: str = Field(default="development", description="Runtime environment")
    app_version: str = Field(default="0.1.0", description="Application version")
    aws_region: str = Field(default="ap-south-1", description="Primary AWS region")

    api_v1_prefix: str = Field(default="/api/v1", description="Versioned API prefix")
    log_level: str = Field(default="INFO", description="Root log level")
    log_format: str = Field(default="json", description="Log output format: json or text")

    cors_origins: Annotated[List[str], NoDecode] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"],
        description="Allowed CORS origins",
    )

    # DynamoDB configuration
    dynamodb_table_name: str = Field(
        default="saathi-dev-core",
        description="DynamoDB single-table name",
    )
    dynamodb_endpoint_url: Optional[str] = Field(
        default=None,
        description="Optional DynamoDB endpoint URL for local development",
    )

    # Amazon Cognito configuration
    cognito_user_pool_id: Optional[str] = Field(
        default=None,
        description="Amazon Cognito User Pool ID",
    )
    cognito_app_client_id: Optional[str] = Field(
        default=None,
        description="Amazon Cognito App Client ID",
    )
    auth_mode: str = Field(
        default="auto",
        description="Auth mode: auto (cognito if pool ID set, else dev in development), cognito, or dev",
    )
    dev_jwt_secret: Optional[str] = Field(
        default=None,
        description="Optional local development JWT signing secret (never used in production)",
    )

    # Phase 2: VoiceProvider, Step Functions & EventBridge Scheduler
    voice_provider: str = Field(
        default="mock",
        description="Voice provider backend: mock or exotel",
    )
    checkin_state_machine_arn: Optional[str] = Field(
        default=None,
        description="AWS Step Functions state machine ARN for check-in workflow",
    )
    scheduler_target_lambda_arn: Optional[str] = Field(
        default=None,
        description="Target Lambda ARN invoked by EventBridge Scheduler",
    )
    scheduler_role_arn: Optional[str] = Field(
        default=None,
        description="IAM role ARN assumed by EventBridge Scheduler",
    )
    scheduler_group_name: str = Field(
        default="default",
        description="EventBridge Scheduler schedule group name",
    )
    checkin_call_timeout_seconds: int = Field(
        default=120,
        description="Timeout waiting for voice provider callback",
    )
    exotel_subdomain: Optional[str] = Field(default=None)
    exotel_caller_id: Optional[str] = Field(default=None)
    exotel_account_sid: Optional[str] = Field(default=None)
    exotel_api_key: Optional[str] = Field(default=None)
    exotel_api_token: Optional[str] = Field(default=None)
    exotel_webhook_secret: Optional[str] = Field(default=None)
    voice_bridge_ws_url: Optional[str] = Field(default=None)

    # Phase 3: Amazon Bedrock Nova AI & Privacy
    bedrock_region: str = Field(
        default="ap-south-1",
        description="AWS region for Amazon Bedrock Nova inference",
    )
    bedrock_model_id: str = Field(
        default="apac.amazon.nova-lite-v1:0",
        description="Amazon Bedrock Nova model or inference profile ID",
    )
    bedrock_enabled: bool = Field(
        default=True,
        description="Use Bedrock Nova when available, with deterministic fallback",
    )
    store_raw_audio: bool = Field(
        default=False,
        description="Never store raw call audio by default",
    )

    # Phase 4: Emergency Incident & Family Notification
    emergency_state_machine_arn: Optional[str] = Field(
        default=None,
        description="AWS Step Functions state machine ARN for emergency escalation",
    )
    emergency_dlq_url: Optional[str] = Field(
        default=None,
        description="SQS Dead-Letter Queue URL for failed emergency workflow events",
    )
    messaging_provider: str = Field(
        default="mock",
        description="Messaging provider: mock, whatsapp, or sms_email",
    )
    whatsapp_phone_number_id: Optional[str] = Field(default=None)
    whatsapp_access_token: Optional[str] = Field(default=None)
    escalation_timeout_seconds: int = Field(
        default=120,
        description="Default timeout waiting for contact acknowledgement before escalating",
    )
    escalate_on_no_response: bool = Field(
        default=True,
        description="Automatically trigger emergency escalation when check-in exhausts retries with NO_RESPONSE",
    )

    # Phase 5: Real-Time WebSocket & CloudWatch Metrics
    websocket_api_endpoint: Optional[str] = Field(
        default=None,
        description="API Gateway WebSocket Management endpoint (https://.../@stage)",
    )
    metrics_namespace: str = Field(
        default="SAATHI/Platform",
        description="CloudWatch custom metrics namespace",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | List[str]) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    aasra_state_machine_arn: Optional[str] = Field(default=None)
    aasra_media_bucket: Optional[str] = Field(default=None)
    aasra_ack_timeout_seconds: int = Field(default=300)
    aasra_route_calculator_name: Optional[str] = Field(default=None)
    aasra_rate_limit_per_10min: Optional[int] = Field(default=None)

    twilio_account_sid: Optional[str] = Field(default=None)
    twilio_auth_token: Optional[str] = Field(default=None)
    twilio_from_number: Optional[str] = Field(default=None)
    public_api_base_url: Optional[str] = Field(default=None)
    public_api_base_url_param: Optional[str] = Field(default=None)
    demo_family_phone: Optional[str] = Field(default=None)

    browser_voice_enabled: bool = Field(default=False)
    voice_temp_bucket: Optional[str] = Field(default=None)

    demo_mode: Optional[bool] = Field(
        default=None,
        description="Enable demo scenarios and seed endpoints; defaults to true only in development",
    )

    @property
    def demo_enabled(self) -> bool:
        return self.app_env.lower() == "development" if self.demo_mode is None else self.demo_mode

    @property
    def aasra_rate_limit(self) -> int:
        if self.aasra_rate_limit_per_10min is not None:
            return self.aasra_rate_limit_per_10min
        return 100 if self.demo_enabled else 5

    @property
    def effective_auth_mode(self) -> str:
        if self.auth_mode in ("cognito", "dev"):
            if self.auth_mode == "dev" and self.app_env.lower() == "production":
                return "cognito"
            return self.auth_mode
        if self.cognito_user_pool_id:
            return "cognito"
        if self.app_env.lower() == "development":
            return "dev"
        return "cognito"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


@lru_cache
def _read_ssm_parameter(param_name: str, region: str) -> Optional[str]:
    try:
        import boto3

        ssm = boto3.client("ssm", region_name=region)
        resp = ssm.get_parameter(Name=param_name)
        return resp["Parameter"]["Value"]
    except Exception:
        return None


def resolve_public_api_base_url(settings: Settings) -> Optional[str]:
    """Return PUBLIC_API_BASE_URL directly or resolve from SSM parameter (avoids CFN cycles)."""
    if settings.public_api_base_url:
        return settings.public_api_base_url
    if settings.public_api_base_url_param:
        return _read_ssm_parameter(settings.public_api_base_url_param, settings.aws_region)
    return None
