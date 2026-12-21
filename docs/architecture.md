# Aasra One architecture

Modular monolith: one FastAPI app (one API Lambda) with `modules/saathi`, `modules/aasra`, `modules/winter` and `shared/` (providers, realtime, Bedrock client). Each long-running workflow is its own Step Functions state machine; locally the same Python functions run in process, and a dev-only deadline loop (every 5 s) performs the timeout branches.

## System

```mermaid
flowchart LR
  web[Next.js web app] -->|HTTPS| api[API Gateway HTTP API]
  web <-->|WebSocket| ws[API Gateway WebSocket]
  api --> fn[API Lambda: FastAPI]
  fn --> ddb[(DynamoDB single table)]
  fn --> s3[(S3 blurred photos, 1-day expiry)]
  fn --> br[Bedrock Nova Lite]
  fn --> rk[Rekognition DetectFaces]
  fn --> pt[Polly / Transcribe]
  fn --> om[Open-Meteo forecast and air quality]
  fn --> sfn1[Saathi check-in SFN]
  fn --> sfn2[Saathi escalation SFN]
  fn --> sfn3[Aasra dispatch SFN]
  sfn2 --> tw[Twilio call to family]
  tw -->|press 1 webhook| api
  fn --> ws
```

## Saathi: check-in to escalation

```mermaid
flowchart TD
  sched[Scheduled or manual check-in] --> call[Voice call to elder, mock locally]
  call -->|answered| conv[Hindi/English conversation]
  conv --> ai{Bedrock analysis or rules}
  ai -->|SAFE| done[Record SAFE]
  ai -->|NEEDS_ASSISTANCE / EMERGENCY| inc[Create incident]
  call -->|no answer| retry{Retries left?}
  retry -->|yes| call
  retry -->|no| inc
  inc --> f1[Contact family 1: message + phone call]
  f1 -->|pressed 1 or dashboard ack| ack[ACKNOWLEDGED, feed updated]
  f1 -->|timeout| f2[Contact family 2]
  f2 -->|pressed 1 or ack| ack
  f2 -->|timeout| review[Manual review: coordinator]
```

When Winter Today reports tonight's low ≤ 4 °C for the elder's city, the greeting adds a heater question and the closed-room warning.

## Aasra: dispatch state machine

```mermaid
stateDiagram-v2
  [*] --> Triage: report (photo blurred in memory)
  Triage --> Match: priority from cues + cold + hour
  Match --> WaitForCrewAck: bed hold + van in one transaction
  Match --> Escalated: no bed / no van
  WaitForCrewAck --> WaitForPickup: crew ACCEPT
  WaitForCrewAck --> ReleaseAndReassign: timeout or coordinator reassign
  ReleaseAndReassign --> WaitForCrewAck: next nearest van
  ReleaseAndReassign --> Escalated: after 3 attempts
  WaitForPickup --> Sheltered: reached shelter (hold becomes occupied)
  WaitForPickup --> NotFound: could not find
  WaitForPickup --> Declined: blanket given
  WaitForPickup --> Escalated: 45 min timeout
  Declined --> RecheckDue: wait 2 h
  Sheltered --> [*]
  NotFound --> [*]
```

Every step writes a case event and broadcasts to the coordinator feed (admins only). Lambda errors retry with backoff; failed steps go to an SQS dead-letter queue.

## Winter Today

```mermaid
flowchart LR
  req[GET /winter/today lat lon] --> cache{15-min cache per 0.1°}
  cache -->|miss| om[Open-Meteo forecast + air quality, 4 s timeouts]
  om --> rules[safety_rules: IMD-style cold, wind chill, fog, EPA AQI]
  cache -->|hit| rules
  rules --> verdict[SAFE / CAUTION / AVOID + reasons EN/HI + angithi tip + links]
  verdict -.->|get_tonight_low| saathi[Saathi heating question]
  verdict -.->|get_tonight_low| aasra[Aasra cold bonus]
```

## AWS & Persistence

- **Region**: `ap-south-1` (Mumbai) for low-latency Indian coverage and local data residency.
- **API & Compute**: API Gateway HTTP API + WebSocket API backed by AWS Lambda (Python 3.12, FastAPI + Mangum) with X-Ray active tracing and CloudWatch structured JSON logging.
- **Data & Storage**: DynamoDB single-table design (`PK`, `SK`, `GSI1`, `PAY_PER_REQUEST`, PITR enabled, TTL for ephemeral holds/records) and S3 with 24-hour lifecycle expiry for blurred incident photos and temporary voice uploads.
- **AI & Voice**: Amazon Bedrock (Nova Lite) for structured intent extraction and scene cues with deterministic rules fallbacks; Amazon Rekognition (`DetectFaces`) for automatic face blurring; Amazon Polly & Transcribe for Hindi/English browser voice; Twilio for emergency family escalation calls.
- **Auth & Secrets**: Amazon Cognito (`FAMILY` and `ADMIN` groups) and AWS Secrets Manager.
