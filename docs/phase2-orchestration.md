# SAATHI — Phase 2: Scheduled Check-in Orchestration

## 1. Architecture Overview

Phase 2 implements reliable, idempotent, asynchronous check-in orchestration using **Amazon EventBridge Scheduler**, **AWS Lambda**, **AWS Step Functions**, **Amazon DynamoDB**, and a pluggable **`VoiceProvider`** interface.

```text
EventBridge Scheduler (cron in profile timezone, e.g. Asia/Kolkata)
        │
        ▼
SaathiSchedulerTriggerFunction (Lambda)
  - Validates profile is active & consent_status == "granted"
  - Acquires atomic DynamoDB idempotency lock (PK=IDEMPOTENCY#<key>)
  - Prevents duplicate concurrent active sessions
        │
        ▼
SaathiCheckinStateMachine (Step Functions)
  ├── InitiateCallAndWait (waitForTaskToken, 120s timeout, Lambda Retry)
  │     └── SaathiInitiateCallFunction -> VoiceProvider.initiate_call()
  │           (Session remains AWAITING_CALLBACK; never marked SAFE on dial)
  │
  ├── Async VoiceProvider Callback (POST /api/v1/checkins/callbacks/voice)
  │     └── Resumes Step Functions via sfn.send_task_success(taskToken)
  │
  ├── EvaluateCallResult (Choice)
  │     ├── NO_ANSWER / BUSY & attempt <= max_retries
  │     │     └── WaitBeforeRetry (retry_delay_seconds) -> IncrementAttempt -> Loop
  │     └── Completed / Retries Exhausted / Timeout
  │           └── SaathiRecordOutcomeFunction
  │                 Records SAFE | NEEDS_ASSISTANCE | EMERGENCY | NO_RESPONSE | UNCERTAIN
```

## 2. VoiceProvider Abstraction

Implemented in `services/api/app/providers/voice.py`:
- **`MockVoiceProvider`**: Development provider that generates a `mock-call-<uuid>` and transitions the session to `AWAITING_CALLBACK` without auto-completing it. Callbacks are delivered via `POST /api/v1/checkins/callbacks/voice` (or simulated from the profile UI).
- **`ExotelVoiceProvider`**: Interface and webhook parser (`parse_callback`) prepared for future production Exotel integration using `EXOTEL_SUBDOMAIN`, `EXOTEL_CALLER_ID`, `EXOTEL_API_KEY`, and `EXOTEL_API_TOKEN` (stored in Secrets Manager).

## 3. Safety & Idempotency Guarantees

1. **Consent Enforcement**: Scheduled and manual check-ins are blocked (`403 Forbidden`) unless `consent_status == "granted"` and `status == "active"`.
2. **Duplicate Prevention**:
   - EventBridge Scheduler triggers use a minute-granularity UTC idempotency key (`sched:<profile_id>:<scheduled_time>:<YYYY-MM-DDTHH:MMZ>`) written atomically with `ConditionExpression="attribute_not_exists(PK)"`.
   - Concurrent active sessions (`PENDING`, `CALL_INITIATED`, `AWAITING_CALLBACK`, `RETRY_SCHEDULED`) on the same profile are rejected with `409 Conflict`.
3. **UTC Storage / IST Display**: All backend timestamps are persisted in UTC ISO-8601 format and formatted in `Asia/Kolkata` (IST) on the dashboard and profile views.
4. **Cancellation**: `POST /api/v1/checkins/sessions/{session_id}/cancel` marks the session `CANCELLED` in DynamoDB and stops any running Step Functions execution via `sfn.stop_execution`.

## 4. AWS Resources (`infrastructure/template.yaml` & `infrastructure/statemachine/checkin_workflow.asl.json`)

- `SaathiCheckinStateMachine` (`AWS::Serverless::StateMachine`, CloudWatch `ALL` logging)
- `StateMachineLogGroup` (`AWS::Logs::LogGroup`, 30-day retention)
- `SaathiSchedulerTriggerFunction` (`AWS::Serverless::Function`)
- `SaathiInitiateCallFunction` (`AWS::Serverless::Function`)
- `SaathiIncrementAttemptFunction` (`AWS::Serverless::Function`)
- `SaathiRecordOutcomeFunction` (`AWS::Serverless::Function`)
- `SaathiSchedulerExecutionRole` (`AWS::IAM::Role` for `scheduler.amazonaws.com`)
- `SaathiApiFunction` updated with `CHECKIN_STATE_MACHINE_ARN`, `SCHEDULER_TARGET_LAMBDA_ARN`, `SCHEDULER_ROLE_ARN`, and public `POST /api/v1/checkins/callbacks/voice` route.

## 5. Deployment Commands (`ap-south-1`)

Run with Docker Desktop running (`--use-container`) or Python 3.12 on `PATH`:

```powershell
cd D:\Projects\saathi\infrastructure
sam validate --template-file template.yaml --region ap-south-1
sam build --template-file template.yaml --use-container
sam deploy --stack-name saathi-dev --region ap-south-1 --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset
```
