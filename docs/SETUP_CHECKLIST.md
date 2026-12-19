# Setup checklist

## Local dev (Harshit): everything in mock mode, no AWS

1. Install Node.js 20+ and Python 3.12/3.13 from python.org (the MSYS2 `python` on PATH cannot build the venv).
2. `Copy-Item .env.example .env`, then set a long random `DEV_JWT_SECRET`. Keep `VOICE_PROVIDER=mock`, `BEDROCK_ENABLED=false`, `DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8001`.
3. Copy the `NEXT_PUBLIC_*` lines into `apps\web\.env.local` (git-ignored).
4. Backend once: `cd services\api; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`.
5. Run three terminals (see README): moto on 8001, uvicorn with `--env-file ..\..\.env` on 8000, `npm run dev` on 3000.
6. Open http://localhost:3000/login and use the one-click demo buttons (this also seeds simulated shelters and vans).
7. Optional real escalation call: set the four `TWILIO_*`/`DEMO_FAMILY_PHONE` values, run `cloudflared tunnel --url http://localhost:8000`, put the https URL in `PUBLIC_API_BASE_URL`, restart the API with `$env:VOICE_PROVIDER="twilio"` for that session only. Trial accounts can call only verified numbers.
8. Before committing: `pytest -q` (37 tests) and `npm run build` pass; `.env` and `.env.local` stay untracked.

## AWS (teammate), in order

1. AWS account in ap-south-1 with an IAM user or SSO role that can create CloudFormation stacks with IAM roles (CAPABILITY_IAM and CAPABILITY_NAMED_IAM), Lambda, API Gateway (HTTP + WebSocket), DynamoDB, S3, SQS, Step Functions, Cognito, CloudWatch, Secrets Manager, EventBridge Scheduler.
2. Install AWS CLI v2, AWS SAM CLI and Docker Desktop; run `aws configure` (or SSO login) for ap-south-1.
3. Bedrock console → Model access → request **Amazon Nova Lite** (ap-south-1); confirm the `apac.amazon.nova-lite-v1:0` inference profile is listed.
4. Check that Polly voice Kajal (neural) and Amazon Transcribe hi-IN are available in ap-south-1 (no setup needed, only availability).
5. Optional: Amazon Location route calculator (Esri or HERE) for road distances; note its name.
6. Optional: Twilio account, a voice-capable number, the demo family phone verified on the trial account.
7. `sam validate --lint` and `sam build --use-container`, then `sam deploy` with the parameters in `docs/DEPLOY.md` (keep `DeployVoiceBridge=false`).
8. Copy the stack outputs into Amplify environment variables, connect the repo in Amplify Hosting (app root `apps/web`), deploy, then update `CorsAllowOrigin` to the Amplify URL and redeploy the stack.
9. Cognito: create the demo users, add the coordinator to the `ADMIN` group.
10. Sign in as admin → `/aasra/control` → *Seed demo data*; run the demo script in the README; check the CloudWatch alarms (API errors, three state machines) are in OK state.
11. After the hackathon: delete the stack (`sam delete`) to stop all charges.
