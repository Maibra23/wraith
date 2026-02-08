# Wraith Documentation

Welcome to the Wraith project documentation. Wraith is a strategic decision intelligence tool that applies game theory to competitive scenarios: users describe situations in natural language; the system recommends optimal strategies with explanations and visualizations. The stack is **full**: backend (FastAPI, Hugging Face or Ollama LLM, solvers, verifiers), frontend (Next.js), and integration are implemented.

---

## Documentation Index

### Getting started and architecture

- **[QUICKSTART.md](./QUICKSTART.md)** – Run backend and frontend locally or with Docker (HF_TOKEN, NEXT_PUBLIC_API_URL).
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** – System diagram, components (frontend, backend, LLM, solvers, verifiers), data flow, design decisions.
- **[API.md](./API.md)** – REST API reference: POST/GET /analyze, refine, health; authentication (X-API-Key); error format and codes.
- **[END_TO_END_USER_JOURNEYS.md](./END_TO_END_USER_JOURNEYS.md)** – User flows (matrix game, bargaining), pipeline steps, and file references.
- **[PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md)** – Project context: overview, tech stack, directories, env vars, testing, quick reference.
- **[MODEL_REGISTRY.md](./MODEL_REGISTRY.md)** – LLM model registry, fallback chain, and deployment notes.
- **[specs/](../specs/)** – Technical specifications and API contracts.

### LLM and E2E reports

- **[HUGGINGFACE_API_AND_E2E.md](./HUGGINGFACE_API_AND_E2E.md)** – Files that call Hugging Face, token/rate limits, API workflow, chat vs text_generation (if present).
- **[E2E_HF_AUTO_MODEL_REPORT.md](./E2E_HF_AUTO_MODEL_REPORT.md)** – E2E test report when HF selects the model (HF_USE_AUTO_MODEL=1) (if present).
- **[LLM_CHAT_VS_TEXT_GENERATION_REPORT.md](./LLM_CHAT_VS_TEXT_GENERATION_REPORT.md)** – Chat completion vs text_generation across registry models (if present).

### Security

- **[SECURITY_GUIDE.md](./SECURITY_GUIDE.md)** – User-facing security guide: prompt injection protection and best practices.
- **[SECURITY_AUDIT.md](./SECURITY_AUDIT.md)** – Security audit: vulnerabilities, threat model, compliance.
- **[SECURITY_CHECKLIST.md](./SECURITY_CHECKLIST.md)** – Pre-deployment security checklist and quick reference.

---

## 🔐 Security Documentation Overview

### For Users

Start with **[SECURITY_GUIDE.md](./SECURITY_GUIDE.md)** to understand:
- How prompt injection protection works
- What happens to your input
- Best practices for using the API
- Examples of safe vs unsafe scenarios

### For Developers

Read **[SECURITY_AUDIT.md](./SECURITY_AUDIT.md)** for:
- Complete threat model
- Known vulnerabilities and mitigations
- Security controls in place
- OWASP Top 10 compliance
- Remediation timeline

### For DevOps/SRE

Use **[SECURITY_CHECKLIST.md](./SECURITY_CHECKLIST.md)** for:
- Pre-deployment checklist
- Quick security validation commands
- Emergency procedures
- Continuous monitoring tasks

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

# List configured secrets
python -c "from backend.src.utils.secrets import get_secrets_manager; \
           import json; \
           sm = get_secrets_manager(); \
           print(json.dumps(sm.list_secrets(), indent=2))"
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
# Backend tests (from repo root)
pytest backend/tests/unit/ -v
pytest backend/tests/integration/test_rate_limiting.py -v

# Validate security config
python scripts/validate-security.py

# Audit dependencies
pip-audit
```

---

## 🎯 Security Priorities by Phase

### Phase 1: MVP (Current)
- ✅ Input sanitization
- ✅ Prompt injection protection
- ✅ Rate limiting
- ✅ Security headers
- ✅ Secret management framework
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

## 📊 Security Metrics

| Metric | Target | Status |
|--------|--------|--------|
| Security Test Coverage | > 80% | 60% ↗️ |
| Dependency Vulnerabilities | 0 High/Critical | TBD |
| OWASP Top 10 Coverage | 100% | 85% |
| Mean Time to Patch | < 7 days | - |

---

## 🚨 Security Contacts

- **Report vulnerabilities:** security@wraith-project.com
- **Security team:** [Team contact]
- **On-call:** [PagerDuty rotation]

### Responsible Disclosure

We follow a responsible disclosure policy:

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
| README.md | Docs | On change | 2026-02-07 |
| QUICKSTART.md, ARCHITECTURE.md, API.md | Engineering | On change | 2026-02-07 |
| SECURITY_GUIDE.md | Product | Quarterly | 2026-02-04 |
| SECURITY_AUDIT.md | Security Team | Monthly | 2026-02-04 |
| SECURITY_CHECKLIST.md | DevOps | Monthly | 2026-02-04 |

**Next Review:** 2026-03-04

---

## 📝 Contributing to Documentation

To update security documentation:

1. Create a branch: `git checkout -b docs/security-update`
2. Make changes to relevant .md files
3. Run spell check: `npm run spellcheck:docs`
4. Submit PR with label `documentation`
5. Security team reviews and approves

**Style Guide:**
- Use clear, concise language
- Include code examples
- Add links to related docs
- Keep checklists actionable
- Update version history

---

**Version:** 1.0  
**Last Updated:** 2026-02-07  
**Maintained By:** Wraith Team
