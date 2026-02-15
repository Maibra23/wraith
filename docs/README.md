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
- **[VISUALIZATION_COVERAGE.md](./VISUALIZATION_COVERAGE.md)** – Complete visualization system documentation: all 35 game types, 7 viz types, frontend components.
- **[LOCAL_LLM_ISSUES_AND_FIXES.md](./LOCAL_LLM_ISSUES_AND_FIXES.md)** – Troubleshooting guide for local LLM setup, common issues, and solutions.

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
| Classic 2×2 Games | 8 | Matrix + Bar + Simplex |
| Bargaining Games | 5 | Pareto Frontier + Bar + Tree |
| Sequential Games | 4 | Game Tree + Matrix + Bar |
| Repeated Games | 4 | Timeline + Matrix + Bar |
| Multi-Player Games | 4 | Matrix (sliced) + Bar + Simplex |
| Signaling Games | 3 | Game Tree + Bar |
| Auction Games | 4 | Bar + Simplex |
| Cooperative Games | 3 | Shapley Breakdown + Bar |

See **[VISUALIZATION_COVERAGE.md](./VISUALIZATION_COVERAGE.md)** for detailed coverage analysis.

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
| README.md | Docs | On change | 2026-02-15 |
| QUICKSTART.md, ARCHITECTURE.md, API.md | Engineering | On change | 2026-02-15 |
| SECURITY.md | Security Team | Monthly | 2026-02-10 |
| VISUALIZATION_COVERAGE.md | Engineering | On change | 2026-02-10 |
| LOCAL_LLM_ISSUES_AND_FIXES.md | Engineering | As needed | 2026-02-05 |
| RESULTS_FLOW_AND_INTEGRATION.md | Engineering | On change | 2026-02-15 |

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
**Last Updated:** 2026-02-15
**Maintained By:** Wraith Team
