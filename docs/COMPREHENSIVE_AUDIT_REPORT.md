# Wraith Project Comprehensive Audit Report

**Date:** 2026-03-14
**Version:** 1.1
**Auditor:** the assistant
**Project:** Wraith - Strategic Decision Intelligence Platform

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Workflow and UX Issues](#2-workflow-and-ux-issues)
3. [Proposed Solutions](#3-proposed-solutions)
4. [Engagement and Product Improvement Plan](#4-engagement-and-product-improvement-plan)
5. [Security Review and Risk Mitigation](#5-security-review-and-risk-mitigation)
6. [Prioritized Action Plan](#6-prioritized-action-plan)

---

## 1. Executive Summary

### Project Overview

Wraith is a Strategic Decision Intelligence platform that uses game theory to analyze competitive scenarios. The system follows a deterministic pipeline:

**Parse (LLM) → Classify (Rules) → Solve (Deterministic) → Verify → Explain (LLM) → Visualize**

- **Backend:** FastAPI + llama-cpp-python (local LLM via Qwen3 GGUF models)
- **Frontend:** Next.js 16 + React 19 + Radix UI + Recharts
- **Test Coverage:** 217+ tests across 9 test files

### Audit Scope

This audit covers three critical areas:
1. **Workflow & UX Analysis** - User journey, friction points, edge cases
2. **Engagement Strategy** - Product improvements and retention mechanisms
3. **Security Review** - Vulnerabilities, data handling, infrastructure risks

### Key Findings Summary

| Category | Critical | High | Medium | Low | Total |
|----------|----------|------|--------|-----|-------|
| UX/Workflow | 4 | 5 | 6 | 8 | 23 |
| Backend/API | 2 | 4 | 5 | 3 | 14 |
| Security | 2 | 4 | 6 | 3 | 15 |
| **Total** | **8** | **13** | **17** | **14** | **52** |

### Risk Level: **CRITICAL**

The presence of hardcoded production secrets in git history and an unauthenticated LLM proxy endpoint require immediate remediation before any production deployment.

### Storage Architecture Note

This project uses **Supabase** as the primary database and **in-memory storage** for sessions/cache. Rate limiting defaults to in-memory but can optionally use external storage.

---

## 2. Workflow and UX Issues

### 2.1 User Journey Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  HOME PAGE                                                                   │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                      │
│  │ Hero Section│ → │Scenario Input│ → │  Validation │                      │
│  │             │    │  (textarea)  │    │   Dialog    │                      │
│  └─────────────┘    └─────────────┘    └──────┬──────┘                      │
│                            │                   │                             │
│                     ┌──────┴──────┐     ┌──────┴──────┐                      │
│                     │   Template   │     │   Guided    │                      │
│                     │   Selector   │     │   Wizard    │                      │
│                     └─────────────┘     └─────────────┘                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  ANALYSIS PROGRESS (5 stages: Parse → Classify → Solve → Verify → Explain) │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  RESULTS PAGE                                                                │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌──────────────┐  │
│  │Recommendation│ → │Visualizations│ → │ Explanation │ → │ What-If      │  │
│  │    Card     │    │   (7 types)  │    │   Panel     │    │ Sliders      │  │
│  └─────────────┘    └─────────────┘    └─────────────┘    └──────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  EXPORT PAGE (PDF/JSON download)                                            │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Workflow Inconsistencies

#### CRITICAL-UX-1: Validation Bypass at 300+ Characters
**Location:** `frontend/src/app/page.tsx:125`
**Issue:** Scenarios with 300+ characters bypass validation entirely, regardless of content quality.
```typescript
if (allPassed || trimmed.length >= 300) {
  runAnalysis();  // Skip dialog - BAD: length shouldn't override semantics
}
```
**Impact:** Low-quality scenarios are analyzed, wasting resources and providing poor results.
**Root Cause:** Assumed correlation between length and quality.

#### CRITICAL-UX-2: Silent Analysis Timeout
**Location:** `frontend/src/components/input/analysis-progress.tsx`
**Issue:** If analysis hangs beyond 600s timeout, the progress indicator shows indefinitely with no cancel option.
**Impact:** User stuck with no feedback on when to give up.
**Root Cause:** No frontend timeout enforcement or cancellation mechanism.

#### CRITICAL-UX-3: Session Expiry Shows Generic Error
**Location:** `frontend/src/components/results/results-page-content.tsx:186-197`
**Issue:** When returning to `/results/OLD_SESSION_ID`, users see "Something went wrong" instead of "This analysis has expired."
**Impact:** Users repeatedly retry a permanently failed request.
**Root Cause:** No error type differentiation in catch block.

#### CRITICAL-UX-4: Focus Not Trapped in Modals
**Location:** `frontend/src/components/input/validation-dialog.tsx`, `guided-wizard.tsx`
**Issue:** Users can Tab through background content while modals are open; focus doesn't return to trigger on close.
**Impact:** Accessibility failure (WCAG 2.4.3 violation).
**Root Cause:** Radix Dialog focus trap not properly configured.

### 2.3 Functional Issues

| ID | Issue | Location | Severity | Impact |
|----|-------|----------|----------|--------|
| FN-1 | No error context on API failures | `api.ts:40-42` | HIGH | Users can't understand why requests fail |
| FN-2 | Re-analysis failures leave stale sliders | `results-page-content.tsx:231-237` | MEDIUM | UX ambiguity; sliders don't revert |
| FN-3 | Export redirects cause context loss | `inline-export-menu.tsx:45` | MEDIUM | User loses scroll position |
| FN-4 | Network timeout without fallback | `api.ts:138` | MEDIUM | User sees timeout on slow connections |
| FN-5 | Template selection persists across mode changes | `page.tsx:139-147` | LOW | Confusing state |

### 2.4 UX Weaknesses

#### Friction Points

| ID | Issue | Location | Impact |
|----|-------|----------|--------|
| UX-1 | Complexity meter hidden until 30 chars | `scenario-input.tsx:156` | New users lack early guidance |
| UX-2 | Validation regex over-matches | `validation-dialog.tsx:196-219` | False positives on valid inputs |
| UX-3 | Beginner mode not persisted | `page.tsx:86` | Setting resets on navigation |
| UX-4 | What-if history limited to 3 runs | `assumption-sliders.tsx:313` | Arbitrary limit, no explanation |
| UX-5 | Presets lack context | `assumption-sliders.tsx:65-90` | "Conservative 25%" without explanation |

#### Confusion Risks

| ID | Issue | Description |
|----|-------|-------------|
| CR-1 | Template scaffold submitted unfilled | Users can submit `[Player A]` as literal text |
| CR-2 | Guided wizard weak validation | Allows single-character names |
| CR-3 | Missing equilibrium data shows empty | No fallback when `payoffs` missing |
| CR-4 | Color-only indicators | Colorblind users can't distinguish confidence levels |

### 2.5 Edge Cases Not Handled

| ID | Edge Case | Current Behavior | Expected Behavior |
|----|-----------|------------------|-------------------|
| EC-1 | Corrupt model files | Silent "failed to initialize" | Specific error about model file |
| EC-2 | GPU memory spike during inference | Possible OOM crash | Graceful degradation to CPU |
| EC-3 | Concurrent refine requests | Race condition, cache inconsistency | Request queuing or optimistic locking |
| EC-4 | Session deleted mid-refinement | Generic error | "Session no longer available" |
| EC-5 | Unknown parameter in refine | Silent ignore | Warning in response |

### 2.6 Performance/Usability Bottlenecks

| ID | Issue | Location | Impact |
|----|-------|----------|--------|
| PB-1 | No code splitting for visualizations | `visualization-tabs.tsx` | ~500KB unnecessary bundle |
| PB-2 | SessionStorage no cleanup | `api.ts:108-134` | Quota exhaustion |
| PB-3 | No `prefers-reduced-motion` support | Multiple framer-motion uses | Battery drain, motion sickness |
| PB-4 | Skeleton loaders don't match content | `results-page-content.tsx:269-274` | Layout shift on load |
| PB-5 | Backend session store unbounded | `session.py:14-26` | Memory leak in long-running servers |

### 2.7 Accessibility Issues

| ID | Issue | WCAG Criterion | Severity |
|----|-------|----------------|----------|
| A11Y-1 | Focus not trapped in modals | 2.4.3 Focus Order | CRITICAL |
| A11Y-2 | Charts have no accessible descriptions | 1.1.1 Non-text Content | HIGH |
| A11Y-3 | Color-only confidence indicators | 1.4.1 Use of Color | MEDIUM |
| A11Y-4 | Tooltips hover-only (not focusable) | 2.1.1 Keyboard | MEDIUM |
| A11Y-5 | No light mode option | 1.4.3 Contrast | LOW |
| A11Y-6 | Missing ARIA current state | 4.1.2 Name, Role, Value | LOW |

---

## 3. Proposed Solutions

### 3.1 Critical Fixes (Week 1)

#### Fix: Validation Logic
**File:** `frontend/src/app/page.tsx:125`
```typescript
// BEFORE
if (allPassed || trimmed.length >= 300) { runAnalysis(); }

// AFTER
if (allPassed) {
  runAnalysis();
} else {
  setValidationOpen(true);
}
```

#### Fix: Session Expiry Handling
**File:** `frontend/src/components/results/results-page-content.tsx:186-197`
```typescript
} catch (e) {
  if (e instanceof Error && e.message.includes('404')) {
    setError('This analysis has expired. Please run a new analysis.');
    // Optionally redirect after 5s
  } else {
    setError(e instanceof Error ? e.message : 'Something went wrong');
  }
}
```

#### Fix: Focus Trap in Dialogs
**File:** `frontend/src/components/input/validation-dialog.tsx`
```typescript
<Dialog.Root open={open} onOpenChange={onOpenChange}>
  <Dialog.Portal>
    <Dialog.Overlay />
    <Dialog.Content
      onOpenAutoFocus={(e) => e.preventDefault()}
      onCloseAutoFocus={() => textareaRef.current?.focus()}
    >
      {/* Content */}
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>
```

#### Fix: Analysis Timeout with Cancellation
**File:** `frontend/src/components/input/analysis-progress.tsx`
```typescript
const [showCancel, setShowCancel] = useState(false);

useEffect(() => {
  const timer = setTimeout(() => setShowCancel(true), 120000); // 2 min
  return () => clearTimeout(timer);
}, []);

// In render:
{showCancel && (
  <button onClick={onCancel} className="text-sm text-muted-foreground">
    Taking too long? Cancel and try again
  </button>
)}
```

### 3.2 High Priority Fixes (Week 2-3)

| Issue | Solution | Effort |
|-------|----------|--------|
| Error context in API | Extend error messages with specific codes | 2h |
| Lazy-load visualizations | Dynamic imports per tab with Suspense | 4h |
| Backend endpoint timeout | `asyncio.wait_for()` wrapper | 2h |
| Rate limit persistence | Use Supabase table for multi-instance rate limiting | 4h |
| Session cleanup task | Background task every 5 minutes | 3h |
| Cache thread safety | Add `threading.Lock()` to SimpleCache | 1h |

### 3.3 Medium Priority Fixes (Month 1)

| Issue | Solution | Effort |
|-------|----------|--------|
| Improve validation regex | Split patterns, add test suite | 8h |
| Mobile textarea height | Media query for `min-h-[200px]` on small screens | 1h |
| Beginner mode persistence | Save to localStorage | 2h |
| Reduced motion support | `useReducedMotion()` hook from framer-motion | 3h |
| Light mode toggle | Theme provider with localStorage persistence | 8h |
| Chart accessibility | Add `aria-label` with tabular description | 6h |

---

## 4. Engagement and Product Improvement Plan

### 4.1 Product Improvements

#### Immediate Value Additions

| Feature | Description | Impact | Effort |
|---------|-------------|--------|--------|
| **Scenario History** | Persist past analyses to localStorage with search | HIGH | 8h |
| **Share Analysis** | Generate shareable links with embedded results | HIGH | 12h |
| **Compare Mode** | Side-by-side comparison of what-if scenarios | MEDIUM | 16h |
| **Real-time Collaboration** | Multiple users refine same scenario | LOW | 40h |

#### Intuitive System Improvements

| Feature | Description | Impact | Effort |
|---------|-------------|--------|--------|
| **Progressive Disclosure** | Start simple, reveal complexity as needed | HIGH | 12h |
| **Contextual Help** | Inline explanations for game theory terms | HIGH | 6h |
| **Smart Defaults** | Pre-populate based on detected scenario type | MEDIUM | 8h |
| **Undo/Redo** | Full state history for what-if exploration | MEDIUM | 10h |

### 4.2 UX Enhancements for Retention

#### Reduce Friction

| Enhancement | Current State | Improved State |
|-------------|---------------|----------------|
| Input Guidance | Shows after 30 chars | Shows from first character |
| Error Messages | Generic "Something went wrong" | Specific actionable guidance |
| Loading States | Generic skeletons | Content-matched placeholders |
| Mobile Experience | Fixed heights, cramped | Responsive, touch-optimized |

#### Increase Engagement

| Mechanism | Description | Implementation |
|-----------|-------------|----------------|
| **Streak Tracking** | "You've analyzed 5 scenarios this week" | localStorage counter + UI badge |
| **Insights Dashboard** | Patterns across your analyses | Aggregate results visualization |
| **Learning Path** | Guided game theory education | Progressive scenario difficulty |
| **Achievement Badges** | Gamification for exploration | Unlock new game types |

### 4.3 Feature Mechanisms for Repeated Usage

| Mechanism | Description | Behavioral Principle |
|-----------|-------------|---------------------|
| **Weekly Digest** | Email summary of new game types/features | Habit formation |
| **Saved Templates** | User-created scenario templates | Investment effect |
| **Export to Slides** | PowerPoint/Google Slides integration | Professional utility |
| **API Access** | Programmatic analysis for power users | Platform stickiness |
| **Mobile PWA** | Installable app experience | Accessibility |

### 4.4 Prioritized Roadmap

#### Phase 1: Foundation (Weeks 1-2)
```
┌─────────────────────────────────────────────────────────────┐
│ MUST HAVE (Critical fixes)                                  │
│ • Fix validation bypass                    [2h]             │
│ • Session expiry handling                  [2h]             │
│ • Focus trap in modals                     [2h]             │
│ • Error context in API                     [2h]             │
│ • Backend timeout enforcement              [2h]             │
└─────────────────────────────────────────────────────────────┘
```

#### Phase 2: Polish (Weeks 3-4)
```
┌─────────────────────────────────────────────────────────────┐
│ SHOULD HAVE (High-impact improvements)                      │
│ • Lazy-load visualizations                 [4h]             │
│ • Scenario history (localStorage)          [8h]             │
│ • Improved validation patterns             [8h]             │
│ • Mobile responsiveness fixes              [4h]             │
│ • Accessibility audit fixes                [8h]             │
└─────────────────────────────────────────────────────────────┘
```

#### Phase 3: Growth (Month 2)
```
┌─────────────────────────────────────────────────────────────┐
│ NICE TO HAVE (Engagement features)                          │
│ • Share analysis links                     [12h]            │
│ • Compare mode                             [16h]            │
│ • Progressive disclosure                   [12h]            │
│ • Light mode support                       [8h]             │
│ • Insights dashboard                       [20h]            │
└─────────────────────────────────────────────────────────────┘
```

#### Phase 4: Scale (Quarter 2)
```
┌─────────────────────────────────────────────────────────────┐
│ FUTURE (Platform expansion)                                 │
│ • API access (public endpoints)            [40h]            │
│ • Real-time collaboration                  [60h]            │
│ • Mobile PWA                               [24h]            │
│ • Export to slides                         [16h]            │
│ • Learning path/gamification               [40h]            │
└─────────────────────────────────────────────────────────────┘
```

### 4.5 Impact vs Effort Matrix

```
                        HIGH IMPACT
                             │
         ┌───────────────────┼───────────────────┐
         │ Scenario History  │ Fix Validation    │
         │ Share Links       │ Session Expiry    │
         │ Compare Mode      │ Error Context     │
         │                   │ Lazy Loading      │
HIGH     │                   │                   │ LOW
EFFORT ──┼───────────────────┼───────────────────┼── EFFORT
         │ API Access        │ Mobile Fixes      │
         │ Collaboration     │ Beginner Mode     │
         │ PWA               │ Reduced Motion    │
         │                   │                   │
         └───────────────────┼───────────────────┘
                             │
                        LOW IMPACT

PRIORITY: Top-right quadrant (High Impact, Low Effort) → Top-left → Bottom-right → Bottom-left
```

---

## 5. Security Review and Risk Mitigation

### 5.1 Critical Vulnerabilities

#### CRITICAL-SEC-1: Hardcoded Secrets in Git History

**Severity:** CRITICAL
**OWASP Category:** A02:2021 - Cryptographic Failures
**Location:** `.env.production` (committed to git)

**Exposed Secrets:**
| Secret | Location | Risk |
|--------|----------|------|
| Supabase Service Role Key | `.env.production:61` | Full database access, bypasses RLS |
| GitHub Personal Access Token | `.env:36` | Repository access |
| HuggingFace API Tokens | `.env:41-42` | API billing abuse |
| Grafana Admin Password | `.env.production:71` | Full monitoring access |
| Analytics HMAC Key | `.env.production:65` | Data forgery |

**Consequences:**
- Anyone with repository access has full Supabase database control
- Secrets remain in git history even if deleted

**Mitigation:**
1. **IMMEDIATE:** Rotate ALL exposed secrets
2. Remove `.env.production` from tracking: `git rm --cached .env.production`
3. Purge git history with BFG Repo-Cleaner
4. Use secrets manager (Vault, AWS Secrets Manager)

#### CRITICAL-SEC-2: Unauthenticated LLM Proxy

**Severity:** CRITICAL
**OWASP Category:** A01:2021 - Broken Access Control
**Location:** `backend/src/api/routes/llm.py:31-78`

**Issue:** `/llm/chat` endpoint has no rate limiting and authentication is disabled by default.

**Consequences:**
- Unlimited LLM API calls (cost abuse)
- Resource exhaustion (DoS)
- Prompt injection attacks

**Mitigation:**
```python
@router.post("/chat")
@limiter.limit("5/minute")  # Add rate limiting
async def chat(request: Request, ...):
    # Add auth check
    if not settings.DEBUG_MODE:
        raise HTTPException(403, "Endpoint disabled in production")
```

### 5.2 High Severity Issues

| ID | Issue | Location | Mitigation |
|----|-------|----------|------------|
| HIGH-SEC-1 | Auth disabled by default | `auth.py:82-85` | Require API_KEYS in production |
| HIGH-SEC-2 | LLM errors leak internal details | `error_handler.py:103` | Generic error messages to clients |
| HIGH-SEC-3 | CSP allows unsafe-inline/eval | `security_headers.py:28-38` | Use nonce-based CSP |
| HIGH-SEC-4 | HSTS not enabled | `security_headers.py:40-44` | Enable in production mode |

### 5.3 Medium Severity Issues

| ID | Issue | Location | Mitigation |
|----|-------|----------|------------|
| MED-SEC-1 | Non-constant-time API key comparison | `auth.py:97` | Use `hmac.compare_digest()` |
| MED-SEC-2 | Session ID path parameter unvalidated | `analyze.py:358-379` | Add UUID validation |
| MED-SEC-3 | In-memory rate limiting (resets on restart) | `rate_limit.py:46` | Use Supabase table for distributed rate limiting |
| MED-SEC-4 | Incomplete prompt injection sanitization | `sanitize.py:49-57` | Multi-layer defense |
| MED-SEC-5 | Supabase service key bypasses RLS | `client.py:44` | Use minimal privilege key |
| MED-SEC-6 | In-memory session store (no persistence) | `session.py` | Consider Supabase sessions table for production |

### 5.4 Security Checklist

| Control | Status | Notes |
|---------|--------|-------|
| No hardcoded secrets | FAIL | Multiple production secrets in git |
| Input validation | PASS | Pydantic models enforce schemas |
| SQL injection prevention | PASS | Parameterized Supabase queries |
| XSS prevention | WARN | CSP weakened by unsafe-inline |
| CSRF protection | N/A | API-only, no cookies |
| Authentication required | FAIL | Disabled when API_KEYS not set |
| Rate limiting | WARN | /llm/chat has none; in-memory storage resets on restart |
| HTTPS enforcement | WARN | HSTS commented out |
| Security headers | PASS | Good baseline set |
| Dependency audit | WARN | Versions from late 2023 |
| Session persistence | WARN | In-memory only; lost on restart |

### 5.5 Recommended Security Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           PRODUCTION ENVIRONMENT                         │
│  ┌─────────────┐                                                        │
│  │   Secrets   │ ← Vault / AWS Secrets Manager / Supabase Vault        │
│  │   Manager   │                                                        │
│  └──────┬──────┘                                                        │
│         │                                                                │
│  ┌──────▼──────┐    ┌─────────────┐    ┌─────────────┐                 │
│  │    NGINX    │ ←→ │   FastAPI   │ ←→ │  In-Memory  │                 │
│  │ (TLS, HSTS) │    │  (API Keys) │    │   Session   │                 │
│  └─────────────┘    └──────┬──────┘    │    Store    │                 │
│                            │           └─────────────┘                  │
│                     ┌──────▼──────┐                                     │
│                     │   Supabase  │ (anon key + RLS for analytics)     │
│                     │  PostgreSQL │ (rate limiting, persistence)        │
│                     └─────────────┘                                     │
└─────────────────────────────────────────────────────────────────────────┘
```

**Note:** The project currently uses in-memory session storage. For production scalability with multiple instances, consider persisting sessions to Supabase.

---

## 6. Prioritized Action Plan

### 6.1 Immediate Actions (Before Any Production Deployment)

**STOP: Do not deploy to production until these are resolved.**

| # | Action | Owner | Time | Status |
|---|--------|-------|------|--------|
| 1 | Rotate ALL exposed secrets | DevOps | 2h | [ ] |
| 2 | Remove `.env.production` from git | DevOps | 30m | [ ] |
| 3 | Purge git history with BFG | DevOps | 2h | [ ] |
| 4 | Disable /llm/chat in production | Backend | 30m | [ ] |
| 5 | Require API_KEYS in production | Backend | 1h | [ ] |

### 6.2 Week 1: Security Hardening

| # | Action | Category | Effort |
|---|--------|----------|--------|
| 6 | Enable HSTS in production | Security | 1h |
| 7 | Tighten CSP (remove unsafe-inline) | Security | 4h |
| 8 | Sanitize error responses | Security | 2h |
| 9 | Add endpoint timeout (asyncio.wait_for) | Backend | 2h |
| 10 | Fix session store thread safety | Backend | 2h |
| 11 | Implement constant-time key comparison | Security | 1h |

### 6.3 Week 2: Critical UX Fixes

| # | Action | Category | Effort |
|---|--------|----------|--------|
| 12 | Fix validation bypass logic | Frontend | 2h |
| 13 | Implement session expiry handling | Frontend | 2h |
| 14 | Add focus trap to modals | Frontend | 3h |
| 15 | Add analysis cancellation | Frontend | 4h |
| 16 | Improve error context in API | Frontend | 2h |
| 17 | Fix re-analysis failure UI | Frontend | 2h |

### 6.4 Week 3-4: Performance & Accessibility

| # | Action | Category | Effort |
|---|--------|----------|--------|
| 18 | Implement lazy-loading for visualizations | Performance | 4h |
| 19 | Add periodic session cleanup | Backend | 3h |
| 20 | Mobile responsiveness fixes | UX | 4h |
| 21 | Chart accessibility (aria-labels) | A11Y | 6h |
| 22 | Color contrast for indicators | A11Y | 2h |
| 23 | Improve validation patterns | UX | 8h |

### 6.5 Month 2: Engagement Features

| # | Action | Category | Effort |
|---|--------|----------|--------|
| 24 | Scenario history persistence | Feature | 8h |
| 25 | Share analysis links | Feature | 12h |
| 26 | Compare mode for what-if | Feature | 16h |
| 27 | Progressive disclosure | UX | 12h |
| 28 | Light mode support | UX | 8h |
| 29 | Insights dashboard | Feature | 20h |

### 6.6 Success Metrics

| Metric | Current | Target (3 months) |
|--------|---------|-------------------|
| Security vulnerabilities (Critical) | 2 | 0 |
| Accessibility compliance (WCAG 2.1 AA) | ~60% | 95%+ |
| First Contentful Paint | Unknown | <1.5s |
| Time to Interactive | Unknown | <3.0s |
| User task completion rate | Unknown | >85% |
| Error message clarity score | Low | High |
| Mobile usability score | Unknown | >90 |

### 6.7 Monitoring & Validation

After implementing fixes:

1. **Security:**
   - Run `pip audit` and `npm audit` weekly
   - Penetration testing before production launch
   - Secret scanning in CI/CD pipeline

2. **UX:**
   - User testing sessions (5+ participants)
   - Analytics on error rates and task completion
   - A/B testing for new features

3. **Performance:**
   - Lighthouse audits (target 90+ for all categories)
   - Bundle size monitoring (<500KB gzipped)
   - API response time monitoring (<2s p95)

---

## Appendix A: File Reference Index

| Category | Key Files |
|----------|-----------|
| **Frontend Entry** | `frontend/src/app/page.tsx`, `frontend/src/app/results/[sessionId]/page.tsx` |
| **Frontend API** | `frontend/src/lib/api.ts` |
| **Frontend Types** | `frontend/src/types/analysis.ts` |
| **Backend Entry** | `backend/src/api/main.py` |
| **Backend Analyzer** | `backend/src/core/analyzer.py` |
| **Backend Routes** | `backend/src/api/routes/analyze.py` |
| **Backend Middleware** | `backend/src/api/middleware/auth.py`, `rate_limit.py`, `error_handler.py` |
| **LLM Provider** | `backend/src/llm/local_provider.py` |
| **Security Config** | `backend/src/api/middleware/security_headers.py` |
| **Session Store** | `backend/src/utils/session.py` (in-memory) |
| **Cache** | `backend/src/utils/cache.py` (in-memory) |
| **Database Client** | `backend/src/analytics/client.py` (Supabase) |

---

## Appendix B: Acronyms

| Acronym | Definition |
|---------|------------|
| A11Y | Accessibility |
| CSP | Content Security Policy |
| HSTS | HTTP Strict Transport Security |
| LLM | Large Language Model |
| OWASP | Open Web Application Security Project |
| PWA | Progressive Web App |
| RLS | Row Level Security (Supabase) |
| UX | User Experience |
| WCAG | Web Content Accessibility Guidelines |

---

**Document Control:**
- Created: 2026-03-14
- Last Updated: 2026-03-14
- Version: 1.1 (Revised to reflect Supabase-only architecture, no Redis)
- Next Review: 2026-04-14
- Owner: Development Team
