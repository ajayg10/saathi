# SAATHI — Phase 3: Conversational Voice AI & Exotel Integration

## 1. Architecture Overview

Phase 3 adds a Hindi/English conversational check-in assistant powered by **Amazon Bedrock Nova** (`apac.amazon.nova-lite-v1:0`) and **Exotel Connect Voice AI** via a dedicated **ECS Fargate** bidirectional WebSocket voice bridge behind an Application Load Balancer.

## 2. Exotel Account Configuration & Test Credentials

To enable real outbound calling and WebSocket streaming with Exotel:
1. **Exotel Account & KYC**: Ensure your Exotel account has outbound voice calling and **Voicebot / Connect Voice AI WebSocket streaming** approved and enabled by Exotel Support.
2. **ExoPhone (Caller ID)**: Provision a verified ExoPhone in `ap-south-1` / India (`EXOTEL_CALLER_ID`).
3. **Secrets & Environment Variables** (store `EXOTEL_API_KEY`, `EXOTEL_API_TOKEN`, and `EXOTEL_WEBHOOK_SECRET` in AWS Secrets Manager, never in git):
   - `VOICE_PROVIDER=exotel`
   - `EXOTEL_SUBDOMAIN=api.exotel.com` (or `api.in.exotel.com` depending on cluster)
   - `EXOTEL_ACCOUNT_SID=<your_exotel_sid>`
   - `EXOTEL_CALLER_ID=<your_verified_exophone>`
   - `EXOTEL_API_KEY=<from_secrets_manager>`
   - `EXOTEL_API_TOKEN=<from_secrets_manager>`
   - `EXOTEL_WEBHOOK_SECRET=<hmac_sha256_secret>`
   - `VOICE_BRIDGE_WS_URL=ws://<VoiceBridgeAlbDns>/ws/exotel` (use `wss://` with ACM TLS listener in production)
4. **Local Testing Without Exotel Approval**:
   - Leave `VOICE_PROVIDER=mock` (or omit Exotel credentials to trigger automatic `MockVoiceProvider` fallback).
   - Use the **Conversational Voice Check-in Simulator** on `/profiles/[profileId]` or `POST /api/v1/profiles/{profile_id}/checkins/simulate-conversation`.

## 3. Amazon Bedrock Nova Configuration & Safety Guardrails

- **Model / Inference Profile**: `apac.amazon.nova-lite-v1:0` in `ap-south-1` (requires Bedrock model access enabled in the AWS Console for the target account).
- **Strict JSON Output**: Every Bedrock response is validated against `CheckinAnalysisResult` (`intent`, `confidence`, `distress_indicators`, `user_requested_help`, `conversation_summary`, `recommended_next_step`).
- **Deterministic Safety Rules**:
  1. AI is strictly an intent-extraction component; deterministic rules enforce final safety outcomes.
  2. Explicit SOS (DTMF `9` or SOS keywords like `"SOS"`, `"bachao"`, `"madad"`, `"emergency"`) ALWAYS resolves to `EMERGENCY`, even if the model outputs `SAFE`.
  3. `UNCERTAIN` never silently becomes `SAFE`; any `SAFE` prediction with `confidence < 0.6` is downgraded to `UNCERTAIN`.
  4. When Bedrock is unavailable, unconfigured, or returns invalid JSON, `deterministic_analyze_transcript` executes automatically.
  5. Raw call audio is **never** stored (`STORE_RAW_AUDIO=false`), and phone numbers are masked from model prompts.

## 4. Provider & Configuration Blockers

- **Exotel Account Approval**: Live outbound PSTN calls and Connect Voice AI WebSocket streaming require an active Exotel account with KYC, ExoPhone provisioning, and Voicebot streaming enabled.
- **Bedrock Model Access**: The target AWS account (`ap-south-1`) must have Amazon Nova model/inference profile access enabled in Amazon Bedrock.
- **ECS Fargate Image & TLS**: Build and push `services/voice-bridge/Dockerfile` to Amazon ECR, pass `VoiceBridgeImage=<ECR_URI>` to `sam deploy`, and attach an ACM certificate for `wss://` in production.
