# Deploying Aasra One (AWS SAM, ap-south-1)

For the teammate who deploys. Everything runs locally without AWS; these steps switch on the real services.

## 0. Before you start

- AWS CLI v2 and AWS SAM CLI installed, Docker Desktop running (needed for `--use-container`).
- Credentials for the target account with permission to create CloudFormation, IAM roles, Lambda, API Gateway, DynamoDB, S3, SQS, Step Functions, Cognito, CloudWatch and Secrets Manager.
- Amazon Bedrock model access for **Amazon Nova Lite** granted in ap-south-1 (Bedrock console, Model access).
- Read `docs/SETUP_CHECKLIST.md`, part "AWS (teammate)".

## 1. Validate and build

```powershell
cd infrastructure
sam validate --lint --template-file template.yaml --region ap-south-1
sam build --template-file template.yaml --use-container
```

`--use-container` matters: Pillow and pydantic-core are compiled packages and must be built for Linux, not Windows.

## 2. Deploy

Copy `samconfig.toml.example` to `samconfig.toml` (git-ignored) or pass everything on the command line:

```powershell
sam deploy --stack-name saathi-dev --region ap-south-1 --resolve-s3 --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM --parameter-overrides Environment=dev CorsAllowOrigin=https://main.YOUR_AMPLIFY_APP_ID.amplifyapp.com DeployVoiceBridge=false DemoMode=true AasraAckTimeoutSeconds=120 VoiceProvider=mock BedrockModelId=apac.amazon.nova-lite-v1:0 BedrockFoundationModelId=amazon.nova-lite-v1:0 RouteCalculatorName=""
```

`CAPABILITY_NAMED_IAM` is required because the scheduler role has a fixed name.

### Parameters

| Parameter | Demo value | Notes |
| --- | --- | --- |
| Environment | `dev` | Name suffix for every resource |
| CorsAllowOrigin | Amplify URL | Must match the frontend origin exactly |
| DeployVoiceBridge | `false` | `true` creates VPC + ALB + ECS Fargate (Exotel bridge): about 25 USD/month always on. Keep `false` |
| DemoMode | `true` | Enables `/aasra/demo/seed`, `/aasra/demo/reset` and Winter Today `?scenario=` |
| AasraAckTimeoutSeconds | `120` | Crew accept deadline; 300 for real use |
| VoiceProvider | `mock` | `twilio` places real escalation calls (see section 5) |
| BedrockModelId | `apac.amazon.nova-lite-v1:0` | Inference profile used by Saathi analysis and Aasra triage |
| BedrockFoundationModelId | `amazon.nova-lite-v1:0` | Used only to scope IAM |
| RouteCalculatorName | empty | Optional Amazon Location route calculator; empty = straight-line × 1.4 |
| TwilioAccountSid / TwilioAuthToken / TwilioFromNumber | empty | Only with `VoiceProvider=twilio`; NoEcho |
| DemoFamilyPhone | empty | Real phone that demo elders may call; NoEcho, never commit it |
| VoiceBridgeImage | default | Only used when DeployVoiceBridge=true |

## 3. Outputs to copy

| Output | Goes to |
| --- | --- |
| ApiEndpointUrl | Amplify env `NEXT_PUBLIC_API_URL` |
| WebSocketApiUrl | Amplify env `NEXT_PUBLIC_WS_URL` |
| CognitoUserPoolId | Amplify env `NEXT_PUBLIC_COGNITO_USER_POOL_ID` |
| CognitoUserPoolClientId | Amplify env `NEXT_PUBLIC_COGNITO_CLIENT_ID` |
| AasraStateMachineArn, AasraMediaBucketName | Already wired into the Lambdas; keep for debugging |

Also set `NEXT_PUBLIC_AWS_REGION=ap-south-1`.

## 4. Amplify Hosting (frontend)

- New app, connect the GitHub repo, branch `feat/aasra-one` (or `main` after merge).
- Monorepo: set app root `apps/web` (env `AMPLIFY_MONOREPO_APP_ROOT=apps/web`). Framework is detected as Next.js SSR.
- Build spec:

```yaml
version: 1
applications:
  - appRoot: apps/web
    frontend:
      phases:
        preBuild:
          commands:
            - npm ci
        build:
          commands:
            - npm run build
      artifacts:
        baseDirectory: .next
        files:
          - "**/*"
      cache:
        paths:
          - node_modules/**/*
          - .next/cache/**/*
```

- Add the five `NEXT_PUBLIC_*` variables from section 3, redeploy, then update the stack's `CorsAllowOrigin` to the final Amplify URL.

## 5. After deploy

1. Cognito: in AWS mode the "one-click demo" buttons and `/auth/dev/*` are disabled. Create users in the user pool, and add the coordinator to the `ADMIN` group.
2. Sign in as the admin, open `/aasra/control`, press **Seed demo data** (shelters and vans, all simulated).
3. Smoke test: `GET {ApiEndpointUrl}/api/v1/winter/today` (public), file a report on `/aasra/report`, watch it in the control room.
4. Twilio (optional): redeploy with `VoiceProvider=twilio` and the four Twilio/demo-phone parameters. Twilio webhooks go to `{ApiEndpointUrl}/api/v1/voice/twilio/...` (public routes, no Cognito). Trial accounts can only call verified numbers and reject some call parameters; the code already avoids them.

## 6. Not verified (no AWS account was used to build this)

- `sam validate --lint` was not run (SAM CLI not installed by request). The template passes `cfn-lint` 1.64 with the SAM transform, zero errors.
- Bedrock Nova Lite access and the `apac.` inference profile in ap-south-1; image input for triage.
- Polly voice **Kajal** (neural, hi-IN and en-IN) and Amazon Transcribe batch with hi-IN and WebM audio in ap-south-1. If Kajal is missing, the browser voice falls back to speechSynthesis automatically.
- Transcribe latency: the API Lambda timeout is 29 s and HTTP API caps at 30 s; long transcriptions return 504 and the UI asks for a typed reply.
- Mangum path handling with the named HTTP API stage (`/dev`): `PUBLIC_API_BASE_URL` includes the stage. If Twilio's signature URL ever mismatches, the per-call proof in the webhook path still authenticates the request.
- Rekognition DetectFaces on the downscaled image; Location `CalculateRouteMatrix` (only if RouteCalculatorName is set).
- Amplify with `output: "standalone"` in `next.config.ts`; remove that line if the Amplify build complains.
- The Step Functions DLQ path (`SendToDlq`) and the `Reassign` task-failure path (`SendTaskFailure` from the control room).
- The 3 remaining `W3005` lint warnings were pre-existing and are harmless.
