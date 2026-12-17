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
