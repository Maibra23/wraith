# Wraith Documentation

Welcome to the Wraith project documentation. Wraith is a strategic decision intelligence tool that applies game theory to competitive scenarios: users describe situations in natural language; the system recommends optimal strategies with explanations and visualizations. The stack is **full**: backend (FastAPI + local LLM, solvers, verifiers), frontend (Next.js), and integration are implemented.

---

## Documentation Index

### Getting Started & Core Documentation

- **[QUICKSTART.md](./QUICKSTART.md)** – Run backend and frontend locally or with Docker. Configure local LLM (Qwen3 GGUF models via llama-cpp-python).
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** – System diagram, components (frontend, backend, LLM, solvers, verifiers), data flow, design decisions.
- **[API.md](./API.md)** – REST API reference: POST/GET /analyze, refine, health; authentication (X-API-Key); error format and codes.
- **[PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)** – Project context: overview, tech stack, directories, env vars, testing, quick reference.
- **[specs/](../specs/)** – Technical specifications and API contracts.

### User Journeys & Implementation

- **[END_TO_END_USER_JOURNEYS.md](./END_TO_END_USER_JOURNEYS.md)** – User flows (matrix game, bargaining), pipeline steps, and file references.
- **[RESULTS_FLOW_AND_INTEGRATION.md](./RESULTS_FLOW_AND_INTEGRATION.md)** – How results are presented and the frontend-backend contract.
- **[USER_SCENARIO_INPUT_GUIDE.md](./USER_SCENARIO_INPUT_GUIDE.md)** – How to write scenarios that analyze well.
- **[CHANGE_REPORT_2026-10.md](./CHANGE_REPORT_2026-10.md)** – October 2026 fixes: outage, model chain, classification, engine and visualization audit.

### Deployment & Operations

- **[DEPLOYMENT_ARCHITECTURE_AND_OPERATIONS.md](./DEPLOYMENT_ARCHITECTURE_AND_OPERATIONS.md)** – Production setup (Vercel + Fly.io + Hugging Face) and how to operate it.
- **[DEPLOYMENT_GUIDE_OPTION_C.md](./DEPLOYMENT_GUIDE_OPTION_C.md)** – Step-by-step deployment of that architecture; **[PHASE3_DEPLOYMENT_EXECUTION.md](./PHASE3_DEPLOYMENT_EXECUTION.md)** – the Fly.io deployment log.
- **[VERCEL_AND_SUPABASE_DEPLOYMENT.md](./VERCEL_AND_SUPABASE_DEPLOYMENT.md)** – Vercel project and Supabase setup.
- **[ENV_VARS_AND_NEXT_STEPS.md](./ENV_VARS_AND_NEXT_STEPS.md)**, **[HF_TOKEN_AND_VERIFICATION.md](./HF_TOKEN_AND_VERIFICATION.md)** – Environment variables and the Hugging Face token.
- **[DOCKER_RUN_GUIDE.md](./DOCKER_RUN_GUIDE.md)**, **[RUNNING_ON_MAC.md](./RUNNING_ON_MAC.md)** – Running locally with Docker or on macOS.
- **[SUPABASE_ANALYTICS.md](./SUPABASE_ANALYTICS.md)**, **[SUPABASE_ANALYTICS_INTEGRATION.md](./SUPABASE_ANALYTICS_INTEGRATION.md)** – Analytics configuration and integration.

### Local LLM

- **[LOCAL_LLM_ISSUES_AND_FIXES.md](./LOCAL_LLM_ISSUES_AND_FIXES.md)** – Troubleshooting guide for local LLM setup, common issues, and solutions.
- **[QWEN3_THINKING_MODE.md](./QWEN3_THINKING_MODE.md)**, **[LLM_MODEL_BENCHMARK.md](./LLM_MODEL_BENCHMARK.md)** – Qwen3 thinking tags and the local model benchmark.
- **[FRONTEND_MEMORY_ANALYSIS.md](./FRONTEND_MEMORY_ANALYSIS.md)** – Why the frontend dev server needs extra memory.

### Security

- **[SECURITY.md](./SECURITY.md)** – Comprehensive security guide covering:
  - Prompt injection protection and input sanitization
  - Rate limiting and API authentication
  - Secret management and deployment checklists
  - Threat model, vulnerability assessment, OWASP compliance
  - Incident response procedures
  - Local LLM security considerations

---

## 🚀 Quick Start - Security Setup

### 1. Secret Management

```bash
# Generate strong secrets
python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))"

# Validate secrets
python -c "from backend.src.utils.secrets import get_secrets_manager; \
           sm = get_secrets_manager(); \
           print('Valid!' if sm.validate_all() else 'Errors: ' + str(sm.get_validation_errors()))"
```

### 2. Rate Limiting

```bash
# Check rate limit configuration
env | grep RATE_LIMIT

# Test rate limiting
for i in {1..70}; do
  curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/health
done | grep 429
```

### 3. Authentication

When `API_KEYS` is set, endpoints (except /, /health, /docs, /openapi.json) require the `X-API-Key` header. When unset, no auth is required (development).

```bash
# With API key (when API_KEYS is set)
curl -X POST http://localhost:8000/analyze/ \
  -H "X-API-Key: your_key" \
  -H "Content-Type: application/json" \
  -d '{"scenario": "At least ten characters of scenario text here."}'
```

### 4. Run Security Tests

From repo root:

```bash
# Backend tests (run from repo root)
python -m pytest backend/tests/ -v

# Validate security config
python scripts/validate-security.py  # if present

# Audit dependencies
pip-audit
```

---

## 📊 System Capabilities

### Supported Game Types (35 Total)

| Category | Count | Visualizations |
|----------|-------|---------------|
| Classic 2×2 Games | 8 | Matrix (every equilibrium marked) + mixed strategy + payoffs (single equilibrium only) |
| Bargaining Games | 5 | Bargaining space (agreement on the efficient line) + agreed split |
| Sequential Games | 4 | Game tree from the solver's payoffs + all move combinations |
| Repeated Games | 4 | "Why cooperation can last" timeline + one-round matrix |
| Multi-Player Games | 4 | Payoff by what the others do + mixed strategy |
| Signaling Games | 3 | Signaling tree with types, beliefs and each type's play |
| Auction Games | 4 | Equilibrium bids + bid curve |
| Cooperative Games | 3 | Shapley breakdown (cost split / value / voting power) |

The builder is `backend/src/api/visualization_builder.py`; `backend/tests/unit/test_visualizations.py` pins what each family shows.

### LLM Provider

**Current:** Local inference with llama-cpp-python
- **Models:** Qwen3 GGUF (8B/32B variants)
- **Provider:** [backend/src/llm/local_provider.py](../backend/src/llm/local_provider.py)
- **Config:** [backend/src/llm/config.py](../backend/src/llm/config.py) (env vars with `WRAITH_` prefix)
- **Features:** GPU/CPU fallback, 90% VRAM cap, Qwen3 thinking tag handling

---

## 🎯 Security Priorities by Phase

### Phase 1: MVP (Current)
- ✅ Input sanitization
- ✅ Prompt injection protection
- ✅ Rate limiting
- ✅ Security headers
- ✅ Secret management framework
- ✅ Local LLM (no external API calls)
- ⚠️ API authentication (optional in dev)

### Phase 2: Beta
- [ ] HTTPS/TLS enforcement
- [ ] Secret migration to vault
- [ ] Redis session storage
- [ ] Enhanced logging
- [ ] Penetration testing

### Phase 3: Production
- [ ] SOC 2 compliance
- [ ] Bug bounty program
- [ ] Advanced monitoring
- [ ] Incident response automation

---

## 🔐 Security Overview

Wraith implements multiple layers of security controls:

### For Users
- **Prompt Injection Protection:** Multi-layered defense with input sanitization and XML tag boundaries
- **Rate Limiting:** Prevents abuse and DoS attacks (configurable per endpoint)
- **API Authentication:** Optional API key auth for production deployments
- **Local LLM:** No data sent to external APIs; all inference runs locally

### For Developers
- **Threat Model:** Complete analysis in [SECURITY.md](./SECURITY.md#threat-model)
- **Vulnerability Assessment:** OWASP Top 10 compliance, known issues tracking
- **Security Controls:** Input validation, output encoding, CORS, security headers
- **Testing:** Unit + integration tests for security features

### For DevOps/SRE
- **Deployment Checklist:** Pre-deployment security validation
- **Monitoring:** Security event logging, rate limit tracking
- **Incident Response:** Defined procedures and escalation paths

See **[SECURITY.md](./SECURITY.md)** for complete details.

---

## 🚨 Security Contacts

- **Report vulnerabilities:** security@wraith-project.com
- **Responsible disclosure policy:** See [SECURITY.md - Responsible Disclosure](./SECURITY.md#responsible-disclosure)

### Responsible Disclosure

1. **Report** - Email security@wraith-project.com with details
2. **Acknowledgment** - We respond within 24 hours
3. **Investigation** - We investigate within 48 hours
4. **Fix** - Critical issues patched within 7 days
5. **Disclosure** - Coordinated disclosure after fix is deployed
6. **Credit** - Public credit to reporter (optional)

**Do NOT:**
- Test against production without permission
- Access or modify user data
- Perform DoS attacks
- Submit automated scanner reports without verification

---

## 📖 Additional Resources

### External Links

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [OWASP Prompt Injection](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)

### Internal Resources

- [GitHub Repository](https://github.com/yourusername/wraith)
- [Project Board](https://github.com/yourusername/wraith/projects)
- [Security Issues](https://github.com/yourusername/wraith/issues?q=label%3Asecurity)

---

## 🔄 Document Maintenance

| Document | Owner | Review Frequency | Last Updated |
|----------|-------|------------------|--------------|
| README.md | Docs | On change | 2026-10-14 |
| QUICKSTART.md, ARCHITECTURE.md, API.md | Engineering | On change | 2026-02-20 |
| SECURITY.md | Security Team | Monthly | 2026-02-10 |
| LOCAL_LLM_ISSUES_AND_FIXES.md | Engineering | As needed | 2026-02-05 |
| RESULTS_FLOW_AND_INTEGRATION.md | Engineering | On change | 2026-02-20 |

**Next Review:** 2026-03-15

---

## 📝 Contributing to Documentation

To update documentation:

1. Create a branch: `git checkout -b docs/update-description`
2. Make changes to relevant .md files
3. Run spell check (if available): `npm run spellcheck:docs`
4. Submit PR with label `documentation`
5. Team reviews and approves

**Style Guide:**
- Use clear, concise language
- Include code examples
- Add links to related docs
- Keep checklists actionable
- Update version history
- Use relative links for internal docs

---

**Version:** 2.1
**Last Updated:** 2026-02-20
**Maintained By:** Wraith Team
