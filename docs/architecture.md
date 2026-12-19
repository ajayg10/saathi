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

---

# SAATHI — Phase 0 Architecture Documentation

## 1. Overview

SAATHI is designed as a modular, serverless-first monorepo separating the user-facing web application (`apps/web`), the Python API service (`services/api`), and declarative AWS infrastructure (`infrastructure`). All AWS resources target **`ap-south-1` (Mumbai)** to minimize latency for Indian households and keep data residency local.

```text
+-----------------------+        HTTPS         +-----------------------------+
|  Next.js Web App      | -------------------> |  AWS API Gateway (HTTP API) |
|  (apps/web)           |                      +--------------+--------------+
+-----------------------+                                     |
                                                              v
+-----------------------+                      +-----------------------------+
|  Amazon Cognito       |  (Future Auth)       |  AWS Lambda (Python 3.12)   |
|  User Pool & Client   | - - - - - - - - - -> |  FastAPI + Mangum           |
+-----------------------+                      +--------------+--------------+
                                                              |
                              +-------------------------------+-------------------------------+
                              |                               |                               |
                              v                               v                               v
               +-----------------------------+ +-----------------------------+ +-----------------------------+
               |  Amazon DynamoDB            | |  AWS Secrets Manager        | |  Amazon CloudWatch          |
               |  Single-Table (PAY_PER_REQ) | |  App Config Placeholder     | |  JSON Logs & Error Alarms   |
               +-----------------------------+ +-----------------------------+ +-----------------------------+
```

## 2. Infrastructure-as-Code Choice: AWS SAM

**AWS SAM** was selected over AWS CDK for Phase 0 because:
1. **Direct Serverless Alignment**: SAATHI's Phase 0 backend is a Python 3.12 FastAPI service packaged for AWS Lambda + HTTP API Gateway. SAM natively models `AWS::Serverless::Function` and `AWS::Serverless::HttpApi` with minimal boilerplate.
2. **Local Parity & Tooling**: `sam validate --lint` and `sam local start-api` provide immediate feedback without requiring a Node.js CDK synthesis runtime or bootstrap stack during early setup.
3. **Readable Declarative Template**: A single YAML template (`infrastructure/template.yaml`) makes security reviews of IAM policies, CloudWatch retention, and Cognito configuration straightforward.

## 3. Component Design

### Frontend (`apps/web`)
- **Framework**: Next.js App Router with TypeScript and Tailwind CSS v4 + shadcn/ui-aligned primitives (`Button`, `Card`, `Badge`).
- **Design System**: Calm, accessible palette using warm off-white (`#FAF7F2`) backgrounds, deep navy (`#13293D`) high-contrast typography, and muted teal (`#2A7B7B`) accents.
- **Live Telemetry**: `SystemStatusCard` polls `GET /health` and `GET /api/v1/status` to verify local/remote backend connectivity.

### Backend (`services/api`)
- **Framework**: FastAPI with Pydantic v2 validation and `pydantic-settings` for environment-driven configuration.
- **Lambda Adapter**: `Mangum` (`app.main.handler`) wraps the ASGI FastAPI app for seamless execution on AWS Lambda behind API Gateway HTTP API.
- **Endpoints**:
  - `GET /health` — liveness probe returning service metadata and UTC timestamp.
  - `GET /api/v1/status` — versioned status endpoint returning region, phase, and capability flags.
- **Observability**: Custom `JsonLogFormatter` emits single-line JSON logs with `request_id`, `method`, `path`, `status_code`, and `duration_ms` for CloudWatch Logs Insights.

### AWS Resources (`infrastructure/template.yaml`)
- **API Gateway (`SaathiHttpApi`)**: HTTP API with CORS configuration and JSON access logging.
- **Lambda (`SaathiApiFunction`)**: Python 3.12 runtime, X-Ray active tracing, least-privilege DynamoDB CRUD policy, and `secretsmanager:GetSecretValue` permission.
- **DynamoDB (`SaathiCoreTable`)**: Single-table design (`PK`, `SK`, and `GSI1`) with `PAY_PER_REQUEST` billing, SSE encryption, and Point-In-Time Recovery enabled.
- **Amazon Cognito (`SaathiUserPool`, `SaathiUserPoolClient`)**: Email-based user pool with strong password policy, provisioned for Phase 1 authentication.
- **CloudWatch (`ApiAccessLogGroup`, `ApiLambdaLogGroup`, `ApiErrorAlarm`)**: 30-day log retention and automated Lambda error alarming.
- **Secrets Manager (`SaathiAppSecret`)**: Auto-generated placeholder secret shell; no credentials are hardcoded in source control.
