# Aasra One

One winter-safety platform for Indian cities, with a shared start screen and two services:

| Part | Route | Who uses it | What it does |
| --- | --- | --- | --- |
| **Winter Today** | `/` | Anyone | Today's temperature, tonight's low, fog, air quality and a plain verdict (Safe / Go out with care / Avoid), in English and Hindi, plus the closed-room angithi/heater warning at night |
| **Saathi** | `/saathi/...` | Families, coordinators | Daily Hindi/English check-ins for elders living alone. No answer or a worrying answer escalates to family 1, then family 2 (now with a real phone call: press 1 to respond), then a coordinator |
| **Aasra** | `/aasra/...` | Citizens, van crews, coordinators | Report a person sleeping out in the cold. Faces are blurred, AI or rules triage sets a priority, a shelter bed and the nearest van are reserved atomically, the crew must accept before a deadline or the job is reassigned, and the reporter sees closure |

Both services feed one real-time feed for coordinators. **All vans, shelters, demo elders and demo cases are simulated** and labelled so in the data and the UI. This project does not claim real rescues.

## Architecture

```text
Next.js (apps/web) ──HTTPS──> API Gateway HTTP API ──> Lambda: FastAPI + Mangum (services/api)
        │                                              ├── modules/saathi   (check-ins, incidents, voice)
        └──WebSocket──> API Gateway WebSocket ──┐      ├── modules/aasra    (intake, triage, dispatch)
                                                 │      ├── modules/winter   (Open-Meteo + safety rules)
                                                 │      └── shared/          (providers, realtime, bedrock)
Step Functions: check-in, emergency escalation, Aasra dispatch (one Lambda per step group)
DynamoDB single table (PK/SK + GSI1, TTL) · S3 blurred photos (1-day expiry) · Bedrock Nova Lite
Rekognition DetectFaces · Polly + Transcribe (browser voice) · Twilio (escalation calls) · Cognito
```

Modular monolith: one FastAPI app and one API Lambda, separate modules per service, separate state machines per workflow. Diagrams of both workflows are in [docs/architecture.md](docs/architecture.md).

Everything runs locally with **no AWS account**: mock voice and messaging, Bedrock off (rules fallback), whole-image blur instead of Rekognition, moto for DynamoDB, and in-process workflows with a dev deadline loop instead of Step Functions. Real AWS services switch on only through environment variables set at deploy time.

## Local run (Windows PowerShell)

Prerequisites: Node.js 20+, Python 3.12 or 3.13 (official Windows installer, not MSYS2).

```powershell
Copy-Item .env.example .env
```

Backend (first time):

```powershell
cd services\api; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Terminal 1, local DynamoDB:

```powershell
cd services\api; .\.venv\Scripts\python.exe -m moto.server -H 127.0.0.1 -p 8001
```

Terminal 2, API (loads the root `.env`):

```powershell
cd services\api; .\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file ..\..\.env --host 127.0.0.1 --port 8000
```

Terminal 3, web app:

```powershell
cd apps\web; npm install; npm run dev
```

Open http://localhost:3000. Tests and build:

```powershell
cd services\api; .\.venv\Scripts\python.exe -m pytest -q
```

```powershell
cd apps\web; npm run build
```

## Demo script (about 4 minutes)

1. **Winter Today** (`/`): verdict for Delhi in English, switch to हिंदी, choose the demo scenario *Cold night*: cold-wave reasons, the angithi warning and links to Saathi and Aasra appear (badge: "Demo scenario (simulated)").
2. **Saathi**: login → *Asha Sharma (demo)*. Open an elder, *Start Check-in*, press *NO_ANSWER* twice (max retries 1): an incident is created, Family 1 is contacted, and after the timeout Family 2 is contacted automatically. With Twilio configured, the family phone rings; pressing 1 acknowledges the incident live on the dashboard.
3. **Simulated check-in**: tick *Cold night (demo)*, *Simulate check-in*: Saathi asks about the heater; send "बहुत ठंड लग रही है, हीटर खराब है" → NEEDS_ASSISTANCE. *Start voice check-in* speaks the questions (Polly in AWS, browser voice locally).
4. **Aasra**: on a phone, `/aasra/report`: photo, location (or map pin), "elderly", note → status page.
5. **Control room** (`/aasra/control`, login as *Platform Admin*): the case appears live with priority and reasons; open Van 1's crew link and do not accept; after 120 s the job moves to Van 2 on the map. Van 2: *Accept* → *Picked up* → *Reached shelter*. The reporter page shows *Safe at shelter*, and `/aasra/shelters` shows the bed counted.

## Winter Today safety rules

`GET /api/v1/winter/today?lat=&lon=` (public) combines Open-Meteo forecast and air-quality data (no API key) into a verdict: `SAFE`, `CAUTION` or `AVOID`, with reasons in English and Hindi.

| Condition | Level |
| --- | --- |
| Tonight's low ≤ 2 °C (severe cold) | AVOID being out late (elders, people without shelter) |
| Tonight's low ≤ 4 °C (cold-wave level) | CAUTION |
| Feels-like ≤ 5 °C (wind chill) | CAUTION |
| Visibility < 200 m (dense fog) / < 50 m | CAUTION for driving / AVOID driving |
| US AQI 101–150 (sensitive groups) | Advice only, level unchanged |
| US AQI 151–200 (unhealthy) | CAUTION |
| US AQI 201–300 (very unhealthy) / > 300 (hazardous) | AVOID outdoor exercise / AVOID |

The temperature thresholds mirror the IMD cold-wave criteria for the plains. The verdict is advisory only and is not an official IMD warning. From 6 PM to 8 AM, or when tonight's low is ≤ 10 °C, the page also shows the closed-room angithi/heater carbon-monoxide warning.

When `DEMO_MODE=true` (default only in development), `?scenario=cold_night|dense_fog|severe_air` overlays fixed simulated readings for demos. Scenario responses are never cached and the page labels them "Demo scenario (simulated)".

## Aasra priority and dispatch

Priority = 30 + elderly 20 + child 20 + no blanket 15 + lying on the ground 10 + visible injury 15 + cold bonus from tonight's low (≤ 2 °C +20, ≤ 4 °C +15, ≤ 8 °C +8) + 5 between 11 PM and 5 AM, capped at 100. The AI only describes cues; it never decides allocation. Shelter type is respected (women alone → women or family shelters, children → family shelters). A bed hold and the van assignment are one DynamoDB transaction, so beds are never oversold.

Privacy: the photo is processed in memory, faces are blurred (whole image locally), EXIF is stripped, only the blurred copy is stored, and it expires after 24 hours. The reporter's status page never shows the photo or the location.

## Deploy

See [docs/DEPLOY.md](docs/DEPLOY.md) (AWS SAM, `ap-south-1`) and [docs/DEPLOY_ENV.md](docs/DEPLOY_ENV.md).

Cost note: the optional Exotel voice bridge (VPC, Application Load Balancer, ECS Fargate task) bills by the hour, roughly 25 USD per month even when idle. It is off by default (`DeployVoiceBridge=false`). Everything else is pay-per-request.

## Repository map

- `apps/web/` Next.js App Router: `app/` routes, `features/{winter,saathi,aasra}` components and API clients, `lib/http.ts` shared fetch wrapper.
- `services/api/` FastAPI: `app/modules/{saathi,aasra,winter}`, `app/shared/{providers,realtime,bedrock}`, `app/core`, `app/db`.
- `infrastructure/` SAM `template.yaml` and Step Functions definitions in `statemachine/`.
- `docs/` architecture and deployment guides ([architecture.md](docs/architecture.md), [DEPLOY.md](docs/DEPLOY.md), [DEPLOY_ENV.md](docs/DEPLOY_ENV.md)).

## AWS AI & Cloud Services

- **Amazon Bedrock (Amazon Nova Lite)**: Saathi conversation intent analysis and Aasra photo/note triage, always backed by deterministic rules fallbacks.
- **Amazon Rekognition, Amazon Polly & Amazon Transcribe**: automatic face blurring on uploaded photos and Hindi/English voice check-in speech synthesis/transcription.
- **Step Functions, DynamoDB, API Gateway & EventBridge Scheduler**: durable escalation/dispatch workflows, atomic shelter bed holds, real-time WebSocket updates, and scheduled check-ins.
