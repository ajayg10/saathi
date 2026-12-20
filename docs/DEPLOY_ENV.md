# Deployed environment for Saathi voice and family calls

Fill in the values yourself; never commit them. Secrets go in the git-ignored `samconfig.toml` or the Lambda console, not in this file.

## SAM parameters (set at `sam deploy`)

| Parameter | Value | Becomes |
| --- | --- | --- |
| `VoiceProvider` | `twilio` | `VOICE_PROVIDER` on the API function and `SaathiEmergencyContactFunction`. It defaults to `mock`, which is why every live contact attempt shows "mock". |
| `TwilioAccountSid` | | `TWILIO_ACCOUNT_SID` |
| `TwilioAuthToken` | | `TWILIO_AUTH_TOKEN` (NoEcho) |
| `TwilioFromNumber` | your Twilio number, E.164 | `TWILIO_FROM_NUMBER` |
| `DemoFamilyPhone` | the one phone allowed to ring for demo profiles, E.164 | `DEMO_FAMILY_PHONE` |

## Environment variables the code reads

Set on the API function and on `SaathiEmergencyContactFunction` (both already receive them from the template once the parameters above are set):

| Variable | Value |
| --- | --- |
| `VOICE_PROVIDER` | `twilio` |
| `TWILIO_ACCOUNT_SID` | |
| `TWILIO_AUTH_TOKEN` | |
| `TWILIO_FROM_NUMBER` | |
| `DEMO_FAMILY_PHONE` | |
| `PUBLIC_API_BASE_URL` | the deployed API base URL, no trailing slash (Twilio webhook URLs are built from it). Optional if the SSM parameter below holds the same URL; this variable wins when both are set. |
| `PUBLIC_API_BASE_URL_PARAM` | already set by the template to `/saathi/<Environment>/public-api-base-url`; that SSM parameter must contain the deployed API base URL |

Set on the API function only (already in the template, check they are present):

| Variable | Value |
| --- | --- |
| `BEDROCK_ENABLED` | `true` |
| `BEDROCK_MODEL_ID` | the Nova model id |
| `BEDROCK_REGION` | the deployment region |
| `BROWSER_VOICE_ENABLED` | `true` (Polly voice and Transcribe in the Voice Agent) |
| `VOICE_TEMP_BUCKET` | the media bucket name (temporary audio for Transcribe) |
| `ESCALATE_ON_NO_RESPONSE` | `true` |
| `EMERGENCY_STATE_MACHINE_ARN` | the emergency state machine ARN |

## After deploying

1. Kamla Devi is a demo profile, so a real call is placed only when her primary contact's number equals `DEMO_FAMILY_PHONE`. If the demo data was seeded before `DEMO_FAMILY_PHONE` was set, edit her primary contact's phone to that number (or reset and re-seed the demo).
2. Clear sessions stuck in `AWAITING_CALLBACK` once, from `services/api` with AWS credentials for the deployed account:
   - `python scripts/clear_stuck_sessions.py` lists them.
   - `python scripts/clear_stuck_sessions.py --apply` marks those idle for over 10 minutes as `EXPIRED`.
3. Twilio trial accounts can only call verified numbers; verify `DEMO_FAMILY_PHONE` in the Twilio console.

Scheduled check-in calls to the elder (`SaathiInitiateCallFunction`, `SaathiSchedulerTriggerFunction`) stay on `VOICE_PROVIDER: mock`; Twilio is used for the family escalation call only.
