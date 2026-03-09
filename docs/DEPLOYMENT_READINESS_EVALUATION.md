# Wraith Deployment Readiness Evaluation

**Date:** 2026-03-08
**Status:** Pre-Production Assessment
**Overall Readiness:** 62% (Needs 3-4 weeks of focused work)

---

## Executive Summary

Wraith demonstrates strong game theory fundamentals with excellent solver coverage (76 tests, 13+ game types) and well-architected backend components. However, **four critical blockers** prevent production deployment:

1. **No Cloud LLM Provider** - HuggingFace integration code missing
2. **Zero Frontend Tests** - UI regressions undetectable
3. **Zero API Endpoint Tests** - Contract violations undetected
4. **CORS/Security Issues** - `allow_origins=["*"]` is production-unsafe

**Recommendation:** Deploy to staging immediately; production deployment in 3-4 weeks after addressing blockers.

---

## Section 1: Component Readiness Scores

| Component | Score | Status | Blockers |
|-----------|-------|--------|----------|
| **Core Pipeline** | 85/100 | Ready | Minor config issues |
| **LLM Service** | 75/100 | Needs Work | Missing timeouts, no cloud provider |
| **Solvers** | 80/100 | Ready | Context modification bug |
| **Verifiers** | 80/100 | Ready | Limited scope (2-player only) |
| **API Routes** | 75/100 | Needs Work | Hardcoded values, security |
| **Visualization Builder** | 85/100 | Ready | None |
| **Frontend - Results** | 75/100 | Needs Work | Mobile issues, number formatting |
| **Frontend - Landing** | 70/100 | Needs Work | Example discovery, mobile layout |
| **Frontend - Export** | 65/100 | Needs Work | PDF quality, dark theme print |
| **Frontend - What-If** | 80/100 | Good | History persistence |
| **Test Coverage** | 45/100 | Critical Gap | 0 frontend/API tests |
| **CI/CD Pipeline** | 60/100 | Incomplete | Frontend tests don't run |
| **Cloud Deployment** | 20/100 | Blocking | No HF provider implementation |

**Overall System Score: 62/100**

---

## Section 2: Critical Blockers (Must Fix Before Production)

### Blocker #1: No HuggingFace Provider Implementation

**Impact:** Cannot deploy to cloud; local GPU required
**Files Needed:**
- `backend/src/llm/hf_serverless_provider.py` (NEW - ~250 LOC)
- `backend/src/api/dependencies.py` (modify provider selection)

**Implementation:**
```python
# hf_serverless_provider.py
class HFServerlessProvider(LLMBase):
    def __init__(self, api_key: str, model_id: str, model_suffix: str = ""):
        self.client = InferenceClient(api_key=api_key)
        self.model_id = model_id + model_suffix

    async def complete(self, prompt: str, ...) -> str:
        response = await self.client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
            ...
        )
        return response.choices[0].message.content
```

**Effort:** 4-6 hours
**Priority:** P0

---

### Blocker #2: Zero Frontend Test Coverage

**Impact:** UI bugs reach production; no regression detection
**Current State:** 0 test files, no Jest/Vitest configuration

**Required Tests (30+ minimum):**
- 10 component tests (GameInput, RecommendationCard, PayoffMatrix, etc.)
- 5 page tests (results, export, landing)
- 5 hook tests (useAnalysis, useExport)
- 10 integration tests (API communication)

**Effort:** 1-2 weeks
**Priority:** P0

---

### Blocker #3: Zero API Endpoint Tests

**Impact:** Breaking changes undetected; contract violations

**Required Tests (30+ minimum):**
```python
# backend/tests/test_api_routes.py
class TestAnalyzeEndpoint:
    async def test_valid_scenario_input()
    async def test_missing_required_fields()
    async def test_invalid_game_type()
    async def test_rate_limiting()
    async def test_session_retrieval()
    async def test_refine_parameters()
```

**Effort:** 3-5 days
**Priority:** P0

---

### Blocker #4: Security Configuration Issues

**Issues:**
1. CORS: `allow_origins=["*"]` allows any origin
2. Docs endpoint public (should disable in production)
3. Rate limiting in-memory only (won't work with load balancing)

**Fixes Required:**
```python
# main.py
allowed_origins = os.getenv("ALLOWED_ORIGINS", "").split(",")
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins)

# Disable docs in production
docs_url = "/docs" if os.getenv("ENV") != "production" else None
```

**Effort:** 2-3 hours
**Priority:** P0

---

## Section 3: Cloud LLM Migration Plan (HuggingFace)

### Recommended Architecture: Option C

| Component | Choice | Cost/Month |
|-----------|--------|------------|
| Frontend | Vercel Hobby | $0 |
| Backend | Fly.io (1GB) | $5.92 |
| LLM Inference | Together AI via HF | $10.80 |
| **Total** | - | **$16.72** |

### Model Migration: Qwen3 (Local) → Qwen2.5-Coder-7B-Instruct (Cloud)

| Aspect | Qwen3 GGUF (Current) | Qwen2.5 (HF) |
|--------|---------------------|--------------|
| Format | Local binary | HTTP API |
| Think tags | `<think>...</think>` | None (no-op) |
| Latency | ~0s (in-process) | ~1-3s (remote) |
| Cost | $0 (VRAM) | ~$0.0006/call |

### Environment Variables (New)

See .env.example. Key vars: WRAITH_LLM_PROVIDER (hf or local), HF_TOKEN, HF_MODEL_ID (default Qwen/Qwen3-14B:nscale), HF_MODEL_FALLBACKS (default Qwen/Qwen3-32B:ovhcloud), HF_TIMEOUT, HF_MAX_RETRIES.

### LLM Setup (Implemented)

- **Use HuggingFace:** Set HF_TOKEN in .env; optionally WRAITH_LLM_PROVIDER=hf. Primary model Qwen/Qwen3-14B:nscale (Nscale), fallback Qwen/Qwen3-32B:ovhcloud (OVHcloud). Run scripts/verify_hf_curl.py or scripts/verify_hf_token.py to confirm.
- **Switch back to local:** Set WRAITH_LLM_PROVIDER=local and set WRAITH_MODEL_DIR, WRAITH_PRIMARY_MODEL, WRAITH_FALLBACK_MODEL. Local LLM code is not removed.
- **Default:** If WRAITH_LLM_PROVIDER is unset and HF_TOKEN is set, app uses HuggingFace (local disabled by default).

### Migration Steps

1. **Week 1:** Implement HF provider, wire dependency injection
2. **Week 2:** Test parse/explain quality vs local Qwen3 (expect <5% regression)
3. **Week 3:** Deploy to Fly.io staging, validate E2E
4. **Week 4:** Production deployment with monitoring

---

## Section 4: UX Improvement Plan

### 4.1 Results Page

**Current Score:** 75/100

#### Recommendation Section Improvements

| Issue | Current | Proposed |
|-------|---------|----------|
| Number formatting | Raw values (1000000) | Formatted (1,000,000) |
| Decimal precision | Variable | Max 2 decimals |
| Equilibrium display | 5 fallback strategies | Simplified with player names |

**Confidence Scale Analysis:**

The confidence scale **should be kept** but improved:
- **Purpose:** Shows how reliably the system classified the game type
- **Current Issue:** Users don't understand what it means
- **Fix:** Add explanatory tooltip:

```
High (80%+): "The game structure is clear and unambiguous"
Moderate (60-79%): "Multiple interpretations could fit; we chose the best match"
Low (<60%): "The scenario is ambiguous; consider rephrasing"
```

**Recommendation ↔ Visualization Connection:**

Currently disconnected. Proposed improvements:
1. **Highlight equilibrium in matrix** - When user hovers recommendation, pulse the corresponding cell
2. **Add "See in chart" button** - Scrolls to visualization and highlights relevant data point
3. **Strategy callout in chart** - Label the recommended strategy on game trees/Pareto frontiers

**Mobile Issues to Fix:**
- Header/nav overlap (48-64px takes 12% of viewport)
- Strategy name text too large (`sm:text-xl`)
- Confidence bar should have max-width on small screens

---

### 4.2 What-If Explorer

**Current Score:** 80/100
**Recommendation:** Keep it, with improvements

#### Purpose Clarification

The What-If Explorer serves a valuable purpose:
- **Sensitivity analysis** - How do outcomes change with different assumptions?
- **Scenario exploration** - Test conservative vs aggressive strategies
- **Educational value** - Understand which parameters matter most

**If removed:** Users would need to re-type scenarios with modified numbers, which is tedious and error-prone.

#### Improvements to Justify Its Presence

1. **Persist history to localStorage** (currently lost on refresh)
   ```typescript
   const [history, setHistory] = useState<HistoryEntry[]>(() => {
     const stored = localStorage.getItem(`wraith-history-${sessionId}`);
     return stored ? JSON.parse(stored) : [];
   });
   ```

2. **Add "Impact Preview"** - Show expected payoff changes before re-analyzing:
   ```
   ┌─ Impact Preview ─────────────────────┐
   │ Risk tolerance: 0.3 → 0.7            │
   │ Expected change: Player 1 +15%, P2 -8%│
   └──────────────────────────────────────┘
   ```

3. **Parameter importance ranking** - Sort sliders by impact magnitude

4. **Comparison mode** - Side-by-side view of original vs modified outcomes

5. **Empty state improvement** - Current messaging is verbose (5-6 lines). Condense to:
   ```
   "No adjustable parameters detected. Add specific numbers to your scenario to unlock."
   ```

---

### 4.3 Landing Page

**Current Score:** 70/100

#### Implementing USER_SCENARIO_INPUT_GUIDE.md

The guide provides excellent user education but risks overwhelming users if shown all at once.

**Recommended Implementation:**

1. **Progressive disclosure** - Start simple, reveal complexity on demand
   ```
   ┌─ Step 1: Describe Your Scenario ─────────────┐
   │ [Textarea: "Who's involved? What can they do?"]│
   │ Character count: 47 (min 10)                  │
   │                                               │
   │ 💡 Need help? [Show tips] [See examples]      │
   └───────────────────────────────────────────────┘
   ```

2. **Smart validation tooltips** (from guide §8.1):
   | Trigger | Tooltip |
   |---------|---------|
   | Empty input | "Start with: Who are the players? What can they do?" |
   | < 100 chars | "Add more detail: payoffs, timing, alternatives" |
   | > 3000 chars | "Consider simplifying. Very long scenarios may process slowly." |
   | No numbers | "Tip: Numeric payoffs improve analysis accuracy" |

3. **Template selector** (from guide §8.4):
   ```
   What type of situation is this?
   ○ Competition (two sides choosing strategies)
   ○ Negotiation (splitting value or reaching agreement)
   ○ Sequential decision (one moves, then the other)
   ○ Auction (bidding for something)
   ○ Coalition (groups forming to share costs/benefits)
   ○ Not sure / Other

   [Selected template pre-fills scaffold in textarea]
   ```

4. **Move examples above the fold on mobile** - Currently below fold; users may not discover them

5. **Shorten placeholder text** - Current 313 chars is too long; reduce to:
   ```
   "Example: Alice and Bob must decide whether to cooperate or compete. If both cooperate, each earns $50..."
   ```

**Implementation Priority:**
1. Template selector (high impact, medium effort)
2. Smart validation tooltips (high impact, low effort)
3. Mobile example visibility (medium impact, low effort)
4. Guided input wizard (medium impact, high effort - Phase 2)

---

### 4.4 Export Page

**Current Score:** 65/100

#### UX Issues

| Issue | Severity | Fix |
|-------|----------|-----|
| PDF blocks UI | High | Use Web Worker for generation |
| Dark theme doesn't print | High | Add print-specific stylesheet |
| Preview max-height cuts content | Medium | Show scroll indicator |
| Quality options use jargon (DPI) | Medium | Add plain-language descriptions |
| No error recovery | Medium | Add retry button in error toast |

#### Technical Performance Improvements

1. **Web Worker for PDF Generation:**
   ```typescript
   const worker = new Worker(new URL('./pdf-worker.ts', import.meta.url));
   worker.postMessage({ analysis, quality });
   worker.onmessage = (e) => downloadBlob(e.data, 'analysis.pdf');
   ```

2. **Print Stylesheet:**
   ```css
   @media print {
     .bg-zinc-900 { background: #ffffff; }
     .text-foreground { color: #000000; }
     .text-primary { color: #0066cc; }
     /* Convert dark theme to light for print */
   }
   ```

3. **Quality Selection UX:**
   ```
   ○ Draft — Quick preview (~200KB)
   ○ Standard — Recommended for sharing (~500KB)
   ○ High — Best for printing (~1.5MB)
   ```

4. **Section size estimates:**
   ```
   ☑ Visualizations (3 charts, +400KB)
   ☑ Explanation (+50KB)
   ☐ What-If History (+20KB)
   ```

#### Visual Quality Improvements

| Current Issue | Solution |
|--------------|----------|
| PDFs look like screenshots | Use vector graphics where possible |
| Charts pixelated at high DPI | Render at 2x and scale down |
| Text not selectable | Use actual text elements, not canvas |
| Colors inconsistent | Use print-friendly color palette |

---

## Section 5: Prioritized Action Plan

### Phase 1: Critical Fixes (Week 1-2)

| Task | Effort | Owner | Status |
|------|--------|-------|--------|
| Implement HF provider | 6 hours | Backend | Blocking |
| Fix CORS configuration | 2 hours | Backend | Blocking |
| Add provider switching | 2 hours | Backend | Blocking |
| Create 15 API tests | 3 days | Backend | Critical |
| Setup Jest for frontend | 4 hours | Frontend | Critical |
| Create 10 component tests | 3 days | Frontend | Critical |
| Fix CI to run frontend tests | 2 hours | DevOps | Critical |

### Phase 2: UX Improvements (Week 2-3)

| Task | Effort | Owner | Status |
|------|--------|-------|--------|
| Add template selector to landing | 4 hours | Frontend | High |
| Add smart validation tooltips | 2 hours | Frontend | High |
| Fix number formatting in results | 2 hours | Frontend | High |
| Add recommendation ↔ viz connection | 4 hours | Frontend | High |
| Implement print stylesheet | 3 hours | Frontend | High |
| Add PDF Web Worker | 4 hours | Frontend | Medium |
| Persist What-If history | 2 hours | Frontend | Medium |
| Mobile responsiveness fixes | 4 hours | Frontend | Medium |

### Phase 3: Production Hardening (Week 3-4)

| Task | Effort | Owner | Status |
|------|--------|-------|--------|
| Deploy to Fly.io staging | 4 hours | DevOps | Required |
| Test HF model quality | 8 hours | QA | Required |
| Load testing (200 users) | 4 hours | DevOps | Required |
| Set up monitoring/alerts | 4 hours | DevOps | Required |
| Implement deployment job | 4 hours | DevOps | Required |
| Create rollback procedure | 2 hours | DevOps | Required |
| Final security audit | 4 hours | Security | Required |

---

## Section 6: Success Criteria

### Pre-Production Checklist

- [ ] HF provider implemented and tested
- [ ] 30+ frontend tests passing
- [ ] 30+ API tests passing
- [ ] Coverage threshold at 75%
- [ ] CORS restricted to allowed origins
- [ ] CI pipeline runs all tests
- [ ] Staging deployment successful
- [ ] HF model quality <5% regression
- [ ] Load test: 200 concurrent users
- [ ] Rollback procedure documented
- [ ] Monitoring dashboards active
- [ ] Cost alerts configured ($25, $50/month)

### Quality Gates

| Metric | Target | Current |
|--------|--------|---------|
| Backend coverage | 75%+ | ~70% |
| Frontend coverage | 60%+ | 0% |
| API coverage | 80%+ | 0% |
| CI green rate | 95%+ | Unknown |
| Deployment success | 99%+ | N/A |
| Mean time to recovery | <5 min | N/A |

---

## Section 7: Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| HF model quality regression | Medium | High | Run full E2E diagnostic before switching |
| Frontend bugs in production | High | High | Add test coverage immediately |
| API contract breaks | High | High | Add API tests, contract validation |
| Cost overrun | Low | Medium | Set billing alerts, monitor weekly |
| Deployment failure | Medium | High | Implement rollback, staging first |
| Security vulnerability | Medium | Critical | Fix CORS, add security tests |

---

## Appendix A: Files to Create/Modify

### New Files

```
backend/src/llm/hf_serverless_provider.py    # HF provider (~250 LOC)
backend/src/llm/hf_config.py                 # HF config (~30 LOC)
backend/tests/test_api_routes.py             # API tests (~500 LOC)
backend/tests/test_hf_provider.py            # HF tests (~100 LOC)
frontend/jest.config.js                      # Jest configuration
frontend/src/setupTests.ts                   # Test utilities
frontend/src/components/__tests__/           # Component tests
```

### Modified Files

```
backend/src/api/dependencies.py              # Provider switching
backend/src/api/main.py                      # CORS, docs_url
.env.example                                 # HF variables
.github/workflows/ci.yml                     # Frontend test execution
frontend/src/components/results/recommendation-card.tsx  # Number formatting
frontend/src/components/export/export-page.tsx           # Print styles
frontend/src/app/page.tsx                    # Template selector
```

---

## Appendix B: Cost Projections

### Monthly Costs by Usage Tier

| Analyses/Month | LLM Calls | Together AI | Fly.io | Total |
|----------------|-----------|-------------|--------|-------|
| 100 | 600 | $0.36 | $5.92 | $6.28 |
| 500 | 3,000 | $1.80 | $5.92 | $7.72 |
| 1,000 | 6,000 | $3.60 | $5.92 | $9.52 |
| 3,000 | 18,000 | $10.80 | $5.92 | $16.72 |
| 10,000 | 60,000 | $36.00 | $5.92 | $41.92 |

*Assumes 6 LLM calls per analysis, $0.0006 per call*

---

## Appendix C: HF Integration Verification (Final Report)

**Will make dev use HF models on your MacBook?**

**YES** – Confirmed working. When you run `make dev`:

1. `.env` is loaded (HF_TOKEN present ✓)
2. `_use_hf()` returns True
3. HFServerlessProvider is instantiated with httpx
4. Model chain: Qwen/Qwen3-14B:nscale → Qwen/Qwen3-32B:ovhcloud

**Is HF integration complete for all analysis moments?**

**YES** – All critical methods work:

| Test | Result |
|------|--------|
| Provider initialization | ✓ is_loaded = True |
| health_check() | ✓ Returns True |
| complete_json() | ✓ Returns valid JSON |
| LLMService.parse_scenario() | ✓ Parses players, timing, info |

**Architecture Summary**

- **make dev**
  - uvicorn loads main.py
  - main.py loads .env (HF_TOKEN)
  - lifespan() calls get_llm_provider()
  - _use_hf() = True (HF_TOKEN present)
  - HFServerlessProvider initialized

- **/analyze POST**
  - get_analyzer() → get_initialized_provider()
  - LLMService(HFServerlessProvider)
  - parse_scenario() → complete_json() → httpx POST to router.huggingface.co
  - disambiguate_classification() → complete_json()
  - explain_solution() → complete()
  - surface_assumptions() → complete_json()

**Conclusion**

HF integration is fully functional and uses only httpx (no OpenAI SDK, no HuggingFace SDK). All methods the local LLM provider used are implemented in the HF provider with identical interfaces.

---

**Report Generated:** 2026-03-08
**Evaluation Scope:** Full stack (backend, frontend, infrastructure, deployment)
**Next Review:** After Phase 1 completion
