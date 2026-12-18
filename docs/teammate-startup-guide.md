# SAATHI — Teammate Startup Guide

Welcome to **SAATHI** (AI-Powered Elderly Safety & Emergency Response Platform). This guide gets you running locally in under 5 minutes.

---

## 1. Clone the Repository

```bash
git clone https://github.com/ajayg10/saathi.git
cd saathi
cp .env.example .env
```

---

## 2. Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.11 or 3.12
- **Docker Desktop** *(optional—needed only for Option A below)*

---

## 3. Running Locally

### Option A: Docker Compose (Recommended if Docker Desktop is running)

```bash
docker compose up --build
```

This starts:
- **DynamoDB Local** on `http://localhost:8001`
- **FastAPI Backend** on `http://localhost:8000`
- **Next.js Frontend** on `http://localhost:3000`

---

### Option B: Local Terminals without Docker Desktop (Windows PowerShell)

1. **Setup Backend Virtual Environment** (first time only):
   ```powershell
   cd services\api
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m pip install "moto[server]>=5.0.0,<6.0.0"
   ```

2. **Terminal 1 — Start Local DynamoDB (`moto.server`)**:
   ```powershell
   cd services\api
   .\.venv\Scripts\python.exe -m moto.server -H 127.0.0.1 -p 8001
   ```

3. **Terminal 2 — Start FastAPI Backend**:
   ```powershell
   cd services\api
   $env:APP_ENV="development"
   $env:AUTH_MODE="dev"
   $env:DYNAMODB_TABLE_NAME="saathi-dev-core"
   $env:DYNAMODB_ENDPOINT_URL="http://127.0.0.1:8001"
   $env:VOICE_PROVIDER="mock"
   $env:MESSAGING_PROVIDER="mock"
   $env:BEDROCK_ENABLED="false"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. **Terminal 3 — Start Next.js Frontend**:
   ```powershell
   cd apps\web
   npm install   # first time only
   npm run dev
   ```

---

## 4. Instant Login (One-Click Demo Accounts)

Open **http://localhost:3000/login** and use the **One-Click Judge Demo Access** buttons (no signup needed):

| Role | Email | Password |
| :--- | :--- | :--- |
| `FAMILY` | `asha@saathi.demo` | `SaathiDemo@123` |
| `FAMILY` | `vikram@saathi.demo` | `SaathiDemo@123` |
| `ADMIN` | `admin@saathi.demo` | `SaathiAdmin@123` |

---

## 5. Key URLs

- **Web App**: http://localhost:3000
- **Real-Time Dashboard**: http://localhost:3000/dashboard
- **Backend Health**: http://localhost:8000/health
- **Swagger API Docs**: http://localhost:8000/docs

---

## 6. Running Tests & Validation

```powershell
# Backend tests (21 tests across Phases 0–5)
cd services\api
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build & typecheck
cd apps\web
npm run build

# AWS SAM template validation
cd infrastructure
sam validate --template-file template.yaml --region ap-south-1
```

---

## 7. Repository Map

- `apps/web/` — Next.js App Router frontend, Cognito/Dev auth, Real-Time Dashboard & Control Room
- `services/api/` — FastAPI backend, DynamoDB persistence, Voice AI, Bedrock Nova analyzer, Step Functions handlers
- `services/voice-bridge/` — ECS Fargate bidirectional WebSocket bridge for Exotel Connect Voice AI
- `infrastructure/` — AWS SAM template (`template.yaml`) and Step Functions ASL definitions (`statemachine/`)
- `docs/` — Architecture, orchestration, and Voice AI setup guides
