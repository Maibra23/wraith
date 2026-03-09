# Wraith Deployment Guide - Option C Architecture

**Date:** 2026-03-09
**Architecture:** Vercel (Frontend) + Fly.io (Backend) + HuggingFace Inference API (LLM)
**Estimated Monthly Cost:** $16.72

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Step 1: HuggingFace Setup](#step-1-huggingface-setup)
4. [Step 2: Fly.io Backend Deployment](#step-2-flyio-backend-deployment)
5. [Step 3: Vercel Frontend Deployment](#step-3-vercel-frontend-deployment)
6. [Step 4: Environment Configuration](#step-4-environment-configuration)
7. [Step 5: Verification & Testing](#step-5-verification--testing)
8. [Monitoring & Alerts](#monitoring--alerts)
9. [Rollback Procedure](#rollback-procedure)
10. [Cost Management](#cost-management)
11. [Troubleshooting](#troubleshooting)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           USER BROWSER                                   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         VERCEL (Frontend)                                │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  Next.js 16 App (Static + SSR)                                  │    │
│  │  - Landing page (scenario input)                                │    │
│  │  - Results page (visualizations, recommendations)               │    │
│  │  - Export page (PDF/JSON/Markdown)                              │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│  Cost: $0 (Hobby tier)                                                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                         HTTPS API calls
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          FLY.IO (Backend)                                │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  FastAPI Application                                            │    │
│  │  - POST /analyze/ (main analysis endpoint)                      │    │
│  │  - GET /analyze/{id} (retrieve session)                         │    │
│  │  - POST /analyze/{id}/refine (what-if adjustments)              │    │
│  │  - GET /health, /health/llm (health checks)                     │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│  Machine: shared-cpu-1x, 1GB RAM                                        │
│  Cost: $5.92/month                                                      │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                         HTTPS API calls
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    HUGGINGFACE INFERENCE API                             │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  Model: Qwen/Qwen3-14B:nscale (Primary)                         │    │
│  │  Fallback: Qwen/Qwen3-32B:ovhcloud                              │    │
│  │                                                                 │    │
│  │  Used for:                                                      │    │
│  │  - parse_scenario() - Extract game structure from text          │    │
│  │  - disambiguate_classification() - Clarify game type            │    │
│  │  - explain_solution() - Generate readable explanations          │    │
│  │  - surface_assumptions() - Identify adjustable parameters       │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│  Cost: ~$0.0006/call × 6 calls/analysis × 3000 analyses = $10.80/month  │
└─────────────────────────────────────────────────────────────────────────┘
```

### Cost Breakdown

| Component | Service | Tier | Monthly Cost |
|-----------|---------|------|--------------|
| Frontend | Vercel | Hobby | $0 |
| Backend | Fly.io | shared-cpu-1x, 1GB | $5.92 |
| LLM Inference | HuggingFace (Together AI) | Pay-per-use | ~$10.80* |
| **Total** | - | - | **$16.72** |

*Based on 3,000 analyses/month (18,000 LLM calls at $0.0006/call)

---

## Prerequisites

### Required Accounts

1. **Vercel Account** - https://vercel.com/signup
2. **Fly.io Account** - https://fly.io/app/sign-up
3. **HuggingFace Account** - https://huggingface.co/join

### Required CLI Tools

```bash
# Install Fly.io CLI
# Windows (PowerShell)
iwr https://fly.io/install.ps1 -useb | iex

# macOS/Linux
curl -L https://fly.io/install.sh | sh

# Verify installation
fly version

# Login to Fly.io
fly auth login
```

### Required Tokens

| Token | Where to Get | Environment Variable |
|-------|--------------|---------------------|
| HuggingFace API Token | https://huggingface.co/settings/tokens | `HF_TOKEN` |
| Fly.io Auth Token | `fly auth token` | For CI/CD |
| Vercel Token | https://vercel.com/account/tokens | For CI/CD |

---

## Step 1: HuggingFace Setup

### 1.1 Create API Token

1. Go to https://huggingface.co/settings/tokens
2. Click "New token"
3. Name: `wraith-production`
4. Type: `Read` (sufficient for inference)
5. Copy the token (starts with `hf_`)

### 1.2 Verify Token Access

```bash
# From wraith root directory
python scripts/verify_hf_token.py
```

Expected output:
```
HF Token: hf_***...*** (valid format)
Testing model access...
Model Qwen/Qwen3-14B:nscale accessible: True
Model Qwen/Qwen3-32B:ovhcloud accessible: True
```

### 1.3 Model Configuration

The HuggingFace provider (`backend/src/llm/hf_serverless_provider.py`) is pre-configured with:

| Setting | Value |
|---------|-------|
| Primary Model | `Qwen/Qwen3-14B:nscale` |
| Fallback Model | `Qwen/Qwen3-32B:ovhcloud` |
| Timeout | 60 seconds |
| Max Retries | 3 |

No changes needed unless you want different models.

---

## Step 2: Fly.io Backend Deployment

### 2.1 Initialize Fly.io App

```bash
cd backend

# Create new Fly.io app
fly launch --name wraith-api --region ord --no-deploy

# This creates fly.toml - review and adjust if needed
```

### 2.2 Create fly.toml Configuration

Create/update `backend/fly.toml`:

```toml
app = "wraith-api"
primary_region = "ord"

[build]
  dockerfile = "Dockerfile"

[env]
  API_HOST = "0.0.0.0"
  API_PORT = "8000"
  WRAITH_LLM_PROVIDER = "hf"
  HF_MODEL_ID = "Qwen/Qwen3-14B:nscale"
  HF_MODEL_FALLBACKS = "Qwen/Qwen3-32B:ovhcloud"
  HF_TIMEOUT = "60"
  HF_MAX_RETRIES = "3"
  RATE_LIMIT_STORAGE = "memory://"
  RATE_LIMIT_DEFAULT = "100/minute"
  RATE_LIMIT_ANALYZE = "10/minute"

[http_service]
  internal_port = 8000
  force_https = true
  auto_stop_machines = true
  auto_start_machines = true
  min_machines_running = 0
  processes = ["app"]

[[http_service.checks]]
  grace_period = "10s"
  interval = "30s"
  method = "GET"
  path = "/health"
  timeout = "5s"

[[vm]]
  cpu_kind = "shared"
  cpus = 1
  memory_mb = 1024
```

### 2.3 Create Backend Dockerfile

Create `backend/Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/

# Expose port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 2.4 Set Secrets

```bash
# Set HuggingFace token (required)
fly secrets set HF_TOKEN=hf_your_token_here

# Set allowed origins for CORS (required)
fly secrets set ALLOWED_ORIGINS=https://wraith.vercel.app,https://your-custom-domain.com

# Optional: API keys for authentication
fly secrets set API_KEYS=your_api_key_1,your_api_key_2
```

### 2.5 Deploy Backend

```bash
# Deploy to Fly.io
fly deploy

# Check deployment status
fly status

# View logs
fly logs
```

### 2.6 Verify Backend Deployment

```bash
# Get the deployed URL
fly info

# Test health endpoint
curl https://wraith-api.fly.dev/health

# Expected response:
# {"status":"healthy","timestamp":"2026-03-09T..."}

# Test LLM health
curl https://wraith-api.fly.dev/health/llm

# Expected response:
# {"status":"healthy","provider":"hf","model":"Qwen/Qwen3-14B:nscale"}
```

---

## Step 3: Vercel Frontend Deployment

### 3.1 Connect Repository to Vercel

1. Go to https://vercel.com/new
2. Import your GitHub repository
3. Select the `frontend` directory as the root
4. Framework preset: Next.js (auto-detected)

### 3.2 Configure Environment Variables

In Vercel project settings → Environment Variables:

| Variable | Value | Environment |
|----------|-------|-------------|
| `NEXT_PUBLIC_API_URL` | `https://wraith-api.fly.dev` | Production |
| `NEXT_PUBLIC_API_URL` | `https://wraith-api-staging.fly.dev` | Preview |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Development |

### 3.3 Configure Build Settings

In Vercel project settings → General:

| Setting | Value |
|---------|-------|
| Framework Preset | Next.js |
| Root Directory | `frontend` |
| Build Command | `npm run build` |
| Output Directory | `.next` |
| Install Command | `npm install` |

### 3.4 Deploy

Vercel automatically deploys on push to main branch. For manual deploy:

```bash
cd frontend

# Install Vercel CLI
npm i -g vercel

# Deploy to production
vercel --prod
```

### 3.5 Custom Domain (Optional)

1. Go to Vercel project settings → Domains
2. Add your custom domain (e.g., `wraith.yourdomain.com`)
3. Update DNS records as instructed
4. Update `ALLOWED_ORIGINS` on Fly.io to include new domain

---

## Step 4: Environment Configuration

### 4.1 Production Environment Variables

**Fly.io (Backend) - via `fly secrets set`:**

```bash
# Required
HF_TOKEN=hf_your_token_here
ALLOWED_ORIGINS=https://wraith.vercel.app

# Optional
API_KEYS=key1,key2  # Enable API key auth
```

**Vercel (Frontend) - via Dashboard:**

```
NEXT_PUBLIC_API_URL=https://wraith-api.fly.dev
```

### 4.2 Staging Environment

Create a separate staging environment:

```bash
# Create staging app on Fly.io
fly launch --name wraith-api-staging --region ord

# Set staging secrets
fly secrets set HF_TOKEN=hf_your_token_here --app wraith-api-staging
fly secrets set ALLOWED_ORIGINS=https://wraith-staging.vercel.app --app wraith-api-staging

# Deploy to staging
fly deploy --app wraith-api-staging
```

On Vercel, use Preview deployments which automatically use the Preview environment variables.

---

## Step 5: Verification & Testing

### 5.1 End-to-End Test

```bash
# Test from command line
curl -X POST https://wraith-api.fly.dev/analyze/ \
  -H "Content-Type: application/json" \
  -d '{"scenario": "Alice and Bob are negotiating a contract. Alice can offer 60-40 or 50-50 split. Bob can accept or reject."}'
```

### 5.2 Frontend Integration Test

1. Open https://wraith.vercel.app
2. Enter a test scenario
3. Click "Analyze scenario"
4. Verify results display correctly

### 5.3 Health Check Endpoints

| Endpoint | Purpose | Expected Response |
|----------|---------|-------------------|
| `GET /health` | Basic health | `{"status":"healthy"}` |
| `GET /health/llm` | LLM provider health | `{"status":"healthy","provider":"hf"}` |
| `GET /` | API info | `{"name":"Wraith API","version":"1.0.0"}` |

### 5.4 Load Testing

```bash
# Install k6
# https://k6.io/docs/get-started/installation/

# Create load test script (load-test.js)
cat > load-test.js << 'EOF'
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 50 },   // Ramp up to 50 users
    { duration: '5m', target: 50 },   // Stay at 50 users
    { duration: '2m', target: 100 },  // Ramp up to 100 users
    { duration: '5m', target: 100 },  // Stay at 100 users
    { duration: '2m', target: 0 },    // Ramp down
  ],
};

export default function () {
  const res = http.get('https://wraith-api.fly.dev/health');
  check(res, { 'status is 200': (r) => r.status === 200 });
  sleep(1);
}
EOF

# Run load test
k6 run load-test.js
```

---

## Monitoring & Alerts

### 6.1 Fly.io Monitoring

Access the Fly.io dashboard at https://fly.io/apps/wraith-api/monitoring

Built-in metrics:
- Request count
- Response times
- Error rates
- Memory/CPU usage

### 6.2 Vercel Analytics

Enable Vercel Analytics in project settings:
- Web Vitals (LCP, FID, CLS)
- Page views
- Unique visitors

### 6.3 HuggingFace Usage

Monitor API usage at https://huggingface.co/settings/billing

Track:
- Total requests
- Token consumption
- Cost per model

### 6.4 Set Up Alerts

**Fly.io Alerts:**

```bash
# Create alert for high error rate
fly alerts create \
  --name "High Error Rate" \
  --type "response_5xx" \
  --threshold 10 \
  --window 5m \
  --email your@email.com
```

**Cost Alerts (Manual):**

Set calendar reminders to check HuggingFace billing at:
- $25/month threshold
- $50/month threshold

### 6.5 Application-Level Monitoring

The backend tracks `cloud_request_count` on the HF provider. Query via:

```bash
curl https://wraith-api.fly.dev/health/llm
# Response includes request count since last restart
```

---

## Rollback Procedure

### 7.1 Backend Rollback (Fly.io)

```bash
# List recent deployments
fly releases --app wraith-api

# Rollback to previous version
fly deploy --image registry.fly.io/wraith-api:v123

# Or rollback to specific release
fly releases rollback v122 --app wraith-api
```

### 7.2 Frontend Rollback (Vercel)

1. Go to Vercel dashboard → Deployments
2. Find the previous working deployment
3. Click "..." → "Promote to Production"

Or via CLI:

```bash
vercel rollback
```

### 7.3 Emergency Procedures

**If backend is down:**
1. Check `fly status` and `fly logs`
2. If OOM: `fly scale memory 2048`
3. If code issue: `fly releases rollback`

**If HuggingFace is down:**
1. Model fallback chain activates automatically
2. If all models fail, `/health/llm` returns unhealthy
3. Consider temporary switch to backup provider

**If frontend is down:**
1. Check Vercel dashboard for build errors
2. Rollback to previous deployment
3. Check environment variables

---

## Cost Management

### 8.1 Cost Monitoring

| Service | Where to Check | Alert Threshold |
|---------|---------------|-----------------|
| Fly.io | https://fly.io/dashboard/billing | $10/month |
| Vercel | https://vercel.com/dashboard/usage | N/A (free tier) |
| HuggingFace | https://huggingface.co/settings/billing | $25/month |

### 8.2 Cost Optimization

**Reduce Fly.io costs:**
```bash
# Enable auto-stop when idle
fly scale count 0 --app wraith-api

# Machine starts automatically on first request
```

**Reduce HuggingFace costs:**
- Use smaller models for simple scenarios
- Cache common analysis patterns
- Implement response caching

### 8.3 Projected Costs by Usage

| Analyses/Month | LLM Calls | HF Cost | Fly.io | Total |
|----------------|-----------|---------|--------|-------|
| 100 | 600 | $0.36 | $5.92 | $6.28 |
| 500 | 3,000 | $1.80 | $5.92 | $7.72 |
| 1,000 | 6,000 | $3.60 | $5.92 | $9.52 |
| 3,000 | 18,000 | $10.80 | $5.92 | $16.72 |
| 10,000 | 60,000 | $36.00 | $5.92 | $41.92 |

---

## Troubleshooting

### Common Issues

| Issue | Symptom | Solution |
|-------|---------|----------|
| CORS error | Browser console shows CORS blocked | Add domain to `ALLOWED_ORIGINS` on Fly.io |
| 502 Bad Gateway | Fly.io returns 502 | Check `fly logs`; may need more memory |
| LLM timeout | Analysis takes >60s and fails | Increase `HF_TIMEOUT` or use smaller model |
| Rate limited | 429 response | Wait or upgrade HF tier |
| Cold start slow | First request takes 5-10s | Enable min_machines_running = 1 in fly.toml |

### Debugging Commands

```bash
# View real-time logs
fly logs -a wraith-api

# SSH into running machine
fly ssh console -a wraith-api

# Check machine status
fly status -a wraith-api

# View secrets (names only)
fly secrets list -a wraith-api
```

### Health Check Failures

If health checks fail:

1. Check if app started: `fly logs -a wraith-api`
2. Check port binding: Ensure `API_PORT=8000`
3. Check dependencies: Verify all pip packages installed
4. Check HF token: Ensure `HF_TOKEN` secret is set

---

## Deployment Checklist

### Pre-Deployment

- [ ] HuggingFace token created and tested
- [ ] Fly.io CLI installed and authenticated
- [ ] Vercel account connected to repository
- [ ] All environment variables documented

### Deployment

- [ ] Backend deployed to Fly.io staging
- [ ] Backend health check passing
- [ ] Backend LLM health check passing
- [ ] Frontend deployed to Vercel preview
- [ ] End-to-end test passing on staging
- [ ] Promote backend to production
- [ ] Promote frontend to production

### Post-Deployment

- [ ] Production health checks passing
- [ ] CORS configured correctly
- [ ] Monitoring dashboards accessible
- [ ] Alerts configured
- [ ] Rollback procedure tested
- [ ] Cost alerts set

---

## Quick Reference

### URLs

| Environment | Frontend | Backend |
|-------------|----------|---------|
| Production | https://wraith.vercel.app | https://wraith-api.fly.dev |
| Staging | https://wraith-staging.vercel.app | https://wraith-api-staging.fly.dev |
| Local | http://localhost:3000 | http://localhost:8000 |

### CLI Commands

```bash
# Fly.io
fly deploy                    # Deploy backend
fly logs                      # View logs
fly status                    # Check status
fly secrets set KEY=value     # Set secret
fly releases rollback         # Rollback

# Vercel
vercel                        # Deploy preview
vercel --prod                 # Deploy production
vercel rollback               # Rollback
vercel env pull               # Pull env vars
```

### Support

- Fly.io: https://community.fly.io
- Vercel: https://vercel.com/help
- HuggingFace: https://discuss.huggingface.co

---

**Document Version:** 1.0
**Last Updated:** 2026-03-09
**Architecture:** Option C (Vercel + Fly.io + HuggingFace)
