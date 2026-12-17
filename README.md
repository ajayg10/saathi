# SAATHI — Elderly Safety & Emergency Response Platform

**Phase 0: Foundation**

SAATHI is an AI-powered elderly safety and emergency response platform. Phase 0 establishes the monorepo structure, accessible Next.js frontend shell, FastAPI backend service, Docker local development environment, and AWS SAM infrastructure definitions targeting `ap-south-1`.

## Repository Structure

```text
saathi/
├── apps/
│   └── web/                # Next.js App Router + TypeScript + Tailwind CSS + shadcn/ui
├── services/
│   └── api/                # Python 3.12 + FastAPI + Mangum (AWS Lambda adapter)
├── infrastructure/
│   ├── template.yaml       # AWS SAM infrastructure definition (ap-south-1)
│   └── samconfig.toml.example
├── docs/
│   └── architecture.md     # Phase 0 architecture & IaC rationale
├── docker-compose.yml      # Local multi-service development environment
└── .env.example            # Environment variable template (no real secrets)
```

## Prerequisites

- **Node.js** 20+ (tested with v24) & **npm**
- **Python** 3.11 / 3.12
- **Docker Desktop** (for containerized local development)
- **AWS SAM CLI** (for infrastructure validation and deployment)

## Local Setup

### 1. Environment Configuration

Copy `.env.example` to `.env` at the repository root:

```bash
cp .env.example .env
```

### 2. Run Backend (FastAPI)

```bash
cd services/api
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify endpoints:
- `GET http://localhost:8000/health`
- `GET http://localhost:8000/api/v1/status`
- Interactive docs: `http://localhost:8000/docs`

Run backend tests:

```bash
cd services/api
pytest
```

### 3. Run Frontend (Next.js)

```bash
cd apps/web
npm install
npm run dev
```

Open `http://localhost:3000` in your browser. The dashboard shell automatically queries `/health` and `/api/v1/status` from `NEXT_PUBLIC_API_URL`.

### 4. Run with Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`

### 5. Validate AWS Infrastructure (AWS SAM)

```bash
cd infrastructure
sam validate --lint
```

## Phase 0 Scope

Phase 0 intentionally **excludes** authentication flows, AI agents, telephony integration, and emergency escalation workflows. Those capabilities will be built on top of this foundation in subsequent phases.
