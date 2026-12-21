# Solstice — Winter Safety, Saathi & Aasra

Solstice is a winter-safety platform for Indian cities combining three modules under one roof:

| Module | Route | Users | Purpose |
| --- | --- | --- | --- |
| **Winter Today** | `/` | Public | Live temperature, tonight's low, fog, AQI, and a plain-language verdict (`SAFE` / `CAUTION` / `AVOID`) in English and Hindi, plus a nighttime closed-room *angithi*/heater warning. |
| **Saathi** | `/saathi/...` | Families, coordinators | Daily Hindi/English voice check-ins for elders living alone. Missed or concerning check-ins escalate sequentially to primary and secondary family contacts (including Twilio voice calls with press-`1` acknowledgement) and then to a coordinator. |
| **Aasra** | `/aasra/...` | Citizens, rescue crews, coordinators | Public reporting for people sleeping out in the cold. Uploaded photos have faces blurred and EXIF stripped before storage, triage assigns priority, a shelter bed and nearest van are reserved in a single DynamoDB transaction, and the case updates in real time. |

*Note: All vans, shelters, and seeded profiles/cases in demo mode are simulated and marked as such in the UI.*

## Architecture

```text
Next.js (apps/web) ──HTTPS──> API Gateway HTTP API ──> Lambda: FastAPI + Mangum (services/api)
        │                                              ├── modules/saathi   (check-ins, incidents, voice)
        └──WebSocket──> API Gateway WebSocket ──┐      ├── modules/aasra    (intake, triage, dispatch)
                                                 │      ├── modules/winter   (Open-Meteo + safety rules)
                                                 │      └── shared/          (providers, realtime, bedrock)
Step Functions: check-in, emergency escalation, Aasra dispatch
DynamoDB single table (PK/SK + GSI1, TTL) · S3 blurred photos (24h expiry) · Bedrock Nova Lite
Rekognition DetectFaces · Polly + Transcribe · Twilio · Cognito · EventBridge Scheduler
```

The backend is structured as a modular monolith: a single FastAPI application with isolated domain modules (`saathi`, `aasra`, `winter`) and dedicated Step Functions state machines for long-running workflows. See [docs/architecture.md](docs/architecture.md) for workflow diagrams.

Everything also runs locally without an AWS account: mock voice/messaging providers, deterministic rules fallback instead of Bedrock, full-image blur instead of Rekognition, `moto` for DynamoDB, and an in-process deadline loop in place of Step Functions.

## Running Locally (Windows PowerShell)

Prerequisites: Node.js 20+ and Python 3.12 or 3.13.

1. Create your environment file:
   ```powershell
   Copy-Item .env.example .env
   ```

2. Install backend dependencies (first time):
   ```powershell
   cd services\api
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

3. Start local DynamoDB (`moto`), the FastAPI server, and the Next.js frontend in three terminals:
   ```powershell
   # Terminal 1 — Local DynamoDB
   cd services\api; .\.venv\Scripts\python.exe -m moto.server -H 127.0.0.1 -p 8001

   # Terminal 2 — FastAPI API
   cd services\api; .\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file ..\..\.env --host 127.0.0.1 --port 8000

   # Terminal 3 — Next.js Web App
   cd apps\web; npm install; npm run dev
   ```

4. Open `http://localhost:3000`.

### Tests & Build

```powershell
# Backend tests
cd services\api; .\.venv\Scripts\python.exe -m pytest -q

# Frontend production build
cd apps\web; npm run build
```

## Winter Today Safety Rules

`GET /api/v1/winter/today?lat=&lon=` combines Open-Meteo forecast and air-quality readings into `SAFE`, `CAUTION`, or `AVOID` with bilingual reasons:

| Condition | Level |
| --- | --- |
| Tonight's low ≤ 2 °C (severe cold) | `AVOID` being out late |
| Tonight's low ≤ 4 °C (cold wave) | `CAUTION` |
| Feels-like ≤ 5 °C (wind chill) | `CAUTION` |
| Visibility < 200 m (dense fog) / < 50 m | `CAUTION` / `AVOID` driving |
| US AQI 101–150 | Advisory note for sensitive groups |
| US AQI 151–200 | `CAUTION` |
| US AQI 201–300 / > 300 | `AVOID` outdoor exercise / `AVOID` |

Thresholds align with IMD plains cold-wave criteria (advisory only). Between 6 PM and 8 AM, or when tonight's low is ≤ 10 °C, the page also surfaces the closed-room *angithi*/heater carbon-monoxide warning.

## Aasra Priority & Privacy

Priority score = `30 + elderly (20) + child (20) + no blanket (15) + lying on ground (10) + visible injury (15) + cold bonus (≤ 2 °C: +20, ≤ 4 °C: +15, ≤ 8 °C: +8) + night bonus 11 PM–5 AM (+5)`, capped at `100`. AI triage extracts scene cues only; deterministic rules compute priority and shelter compatibility. Shelter bed holds and van assignments execute in a single DynamoDB transaction to prevent double-booking.

Uploaded photos are processed in memory, faces are blurred via Rekognition (or full-image blur locally), EXIF metadata is stripped, and stored images expire after 24 hours. Public reporter status pages never expose photos or coordinates.

## Deployment

AWS infrastructure is defined with AWS SAM in [infrastructure/template.yaml](infrastructure/template.yaml) targeting `ap-south-1`, with the frontend hosted on AWS Amplify. See [docs/DEPLOY.md](docs/DEPLOY.md) and [docs/DEPLOY_ENV.md](docs/DEPLOY_ENV.md) for deployment steps and environment configuration.

*Cost note: The optional Exotel ECS/ALB voice bridge is disabled by default (`DeployVoiceBridge=false`) to avoid idle hourly charges.*

## Repository Structure

- `apps/web/` — Next.js App Router frontend (`src/app/`, `src/features/`, `components/landing/`)
- `services/api/` — FastAPI backend (`app/modules/{saathi,aasra,winter}`, `app/shared/`, `app/core/`, `app/db/`)
- `infrastructure/` — AWS SAM template (`template.yaml`) and Step Functions definitions (`statemachine/`)
- `docs/` — [Architecture](docs/architecture.md), [Deployment Guide](docs/DEPLOY.md), and [Environment Reference](docs/DEPLOY_ENV.md)
