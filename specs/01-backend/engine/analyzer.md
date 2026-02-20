# Analyzer Engine Specification

<!-- Specification for main orchestration engine -->

Implementation: `backend/src/core/analyzer.py` (orchestration), `backend/src/api/routes/analyze.py` (routes and response formatting). Pipeline context is carried via `PipelineContext` for downstream stages (e.g. explanation, verification status).

1. Analyzer Class
pythonfrom dataclasses import dataclass
from typing import Optional, List
from enum import Enum

class AnalysisStep(Enum):
    PARSING = "parsing"
    CLASSIFICATION = "classification"
    SOLVING = "solving"
    VERIFICATION = "verification"
    EXPLANATION = "explanation"

@dataclass
class AnalysisResult:
    """Complete result of game theory analysis."""
    session_id: str
    success: bool
    
    # Intermediate results
    game_context: Optional[GameContext] = None
    classification: Optional[GameClassification] = None
    solution: Optional[SolverResult] = None
    verification: Optional[VerificationResult] = None
    explanation: Optional[str] = None
    
    # Metadata
    current_step: AnalysisStep = AnalysisStep.PARSING
    error_message: Optional[str] = None
    warnings: List[str] = None
    total_time_ms: float = 0.0
    
    # For refinement
    assumptions: List[str] = None
    adjustable_parameters: List[Dict] = None


class Analyzer:
    """
    Orchestrates the full game theory analysis pipeline.
    
    Pipeline:
    1. Parse scenario → GameContext
    2. Classify game → GameType
    3. Solve game → Equilibrium
    4. Verify solution → Confirmation
    5. Explain result → Human-readable text
    """
    
    def __init__(
        self,
        llm_service: LLMService,
        solver_factory: SolverFactory,
        verifier: Any,  # Composite: equilibrium + bargaining verification
        session_store: Optional[Any] = None,
    ):
        self.llm = llm_service
        self.solvers = solver_factory
        self.verifier = verifier
        self.session_store = session_store
        self._classifier = GameClassifier()  # backend.src.game_theory.rules
    
    async def analyze(self, scenario: str) -> AnalysisResult:
        """
        Run complete analysis pipeline.
        
        Args:
            scenario: Natural language description
            
        Returns:
            AnalysisResult with all components
        """
        pass
    
    async def refine(
        self,
        session_id: str,
        param_adjustments: Dict[str, float],
    ) -> AnalysisResult:
        """
        Re-run analysis with updated parameters.
        Keeps parsed context, re-runs from solving step.
        """
        pass
2. Pipeline Implementation
pythonasync def analyze(self, scenario: str) -> AnalysisResult:
    import time
    import uuid
    
    start_time = time.time()
    session_id = str(uuid.uuid4())
    result = AnalysisResult(session_id=session_id, success=False)
    
    try:
        # Step 1: Parse
        result.current_step = AnalysisStep.PARSING
        context = await self.llm.parse_scenario(scenario)
        result.game_context = context
        
        # Step 2: Classify
        result.current_step = AnalysisStep.CLASSIFICATION
        classification = self._classify(context)
        
        # If uncertain, use LLM to disambiguate
        if classification.requires_disambiguation:
            game_type, conf, reason = await self.llm.disambiguate_classification(
                context, classification.candidates
            )
            classification = GameClassification(
                primary_classification=game_type,
                confidence=conf,
                reasoning=reason
            )
        result.classification = classification
        
        # Step 3: Solve
        result.current_step = AnalysisStep.SOLVING
        solver_result = self.solvers.solve(context, classification.primary_classification)
        if not solver_result.success:
            result.error_message = solver_result.error_message
            return result
        result.solution = solver_result
        
        # Step 4: Verify
        result.current_step = AnalysisStep.VERIFICATION
        verification = self._verify(solver_result, context)
        result.verification = verification
        if not verification.is_valid:
            result.warnings = result.warnings or []
            result.warnings.append(f"Verification warning: {verification.reason}")
        
        # Step 5: Explain
        result.current_step = AnalysisStep.EXPLANATION
        explanation = await self.llm.explain_solution(
            context,
            classification.primary_classification,
            solver_result.equilibrium or solver_result.bargaining_solution,
            self._extract_assumptions(context, solver_result)
        )
        result.explanation = explanation
        
        # Surface assumptions for refinement
        assumptions_data = await self.llm.surface_assumptions(context, solver_result)
        result.assumptions = assumptions_data.get("critical_assumptions", [])
        result.adjustable_parameters = assumptions_data.get("adjustable_parameters", [])
        
        result.success = True
        
    except Exception as e:
        result.error_message = str(e)
    
    result.total_time_ms = (time.time() - start_time) * 1000
    return result


def _classify(self, context: GameContext) -> GameClassification:
    """Run rule-based classification."""
    from backend.src.game_theory import classify_game
    return classify_game(context)


def _verify(self, solver_result: SolverResult, context: GameContext) -> VerificationResult:
    """Verify the solution."""
    if solver_result.equilibrium:
        return self.verifier.verify_equilibrium(solver_result.equilibrium, context)
    elif solver_result.bargaining_solution:
        return self.verifier.verify_bargaining(solver_result.bargaining_solution)
    return VerificationResult(is_valid=True)


def _extract_assumptions(self, context: GameContext, result: SolverResult) -> List[str]:
    """Extract assumptions made during analysis."""
    assumptions = []
    
    if context.ambiguities:
        assumptions.extend([f"Ambiguity resolved: {a}" for a in context.ambiguities])
    
    if not context.payoffs:
        assumptions.append("Payoffs estimated based on game type")
    
    if context.outside_options:
        for player, batna in context.outside_options.items():
            assumptions.append(f"{player} BATNA = {batna}")
    
    return assumptions
3. Session Management
pythonfrom datetime import datetime, timedelta
from typing import Dict, Optional

class SessionStore:
    """In-memory session storage with TTL."""
    
    def __init__(self, ttl_minutes: int = 60):
        self._sessions: Dict[str, AnalysisResult] = {}
        self._timestamps: Dict[str, datetime] = {}
        self.ttl = timedelta(minutes=ttl_minutes)
    
    def save(self, result: AnalysisResult) -> str:
        """Save analysis result, return session_id."""
        self._sessions[result.session_id] = result
        self._timestamps[result.session_id] = datetime.now()
        return result.session_id
    
    def get(self, session_id: str) -> Optional[AnalysisResult]:
        """Retrieve session if exists and not expired."""
        if session_id not in self._sessions:
            return None
        
        if datetime.now() - self._timestamps[session_id] > self.ttl:
            self.delete(session_id)
            return None
        
        return self._sessions[session_id]
    
    def delete(self, session_id: str) -> bool:
        """Delete session."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            del self._timestamps[session_id]
            return True
        return False
    
    def cleanup_expired(self):
        """Remove all expired sessions."""
        now = datetime.now()
        expired = [
            sid for sid, ts in self._timestamps.items()
            if now - ts > self.ttl
        ]
        for sid in expired:
            self.delete(sid)
4. API Routes
pythonfrom fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel

app = FastAPI(title="Wraith API", version="1.0.0")

# Request/Response Models
class AnalyzeRequest(BaseModel):
    scenario: str

class RefineRequest(BaseModel):
    analysis_id: str  # Must match path session_id
    param_adjustments: Dict[str, float]

class AnalyzeResponse(BaseModel):
    session_id: str
    success: bool
    game_type: Optional[str]
    recommendation: Optional[str]
    explanation: Optional[str]
    payoffs: Optional[Dict[str, float]]
    confidence: Optional[float]
    warnings: List[str]
    assumptions: List[Dict]
    adjustable_parameters: List[Dict]
    error: Optional[str]

# Routes (prefix /analyze in actual app; see backend/src/api/routes/analyze.py)
@app.post("/analyze/", response_model=AnalyzeResponse)
async def analyze_scenario(request: AnalyzeRequest):
    """Analyze a game theory scenario."""
    result = await analyzer.analyze(request.scenario)
    session_store.save(result)
    return _format_response(result)

@app.get("/analyze/{session_id}", response_model=AnalyzeResponse)
async def get_analysis(session_id: str):
    """Retrieve a previous analysis."""
    result = session_store.get(session_id)
    if not result:
        raise HTTPException(status_code=404, detail="Session not found")
    return _format_response(result)

@app.post("/analyze/{session_id}/refine", response_model=AnalyzeResponse)
async def refine_analysis(session_id: str, request: RefineRequest):
    """Refine an analysis with updated parameters."""
    result = session_store.get(session_id)
    if not result:
        raise HTTPException(status_code=404, detail="Session not found")
    
    refined = await analyzer.refine(session_id, request.param_adjustments)
    session_store.save(refined)
    return _format_response(refined)

@app.get("/health")
async def health_check():
    """Check API and LLM health."""
    llm_healthy = await llm_client.health_check()
    return {
        "status": "healthy" if llm_healthy else "degraded",
        "llm_available": llm_healthy
    }

def _format_response(result: AnalysisResult) -> AnalyzeResponse:
    """Convert internal result to API response."""
    response = AnalyzeResponse(
        session_id=result.session_id,
        success=result.success,
        warnings=result.warnings or [],
        assumptions=[],
        adjustable_parameters=result.adjustable_parameters or [],
        error=result.error_message
    )
    
    if result.classification:
        response.game_type = result.classification.primary_classification.value
        response.confidence = result.classification.confidence
    
    if result.solution and result.solution.equilibrium:
        eq = result.solution.equilibrium
        response.recommendation = eq.strategies.get("player_1", "")
        response.payoffs = eq.payoffs
    
    if result.explanation:
        response.explanation = result.explanation
    
    if result.assumptions:
        response.assumptions = [
            {"assumption": a} if isinstance(a, str) else a
            for a in result.assumptions
        ]
    
    return response
5. Dependency Injection
pythonfrom functools import lru_cache

@lru_cache()
def get_llm_service() -> LLMService:
    client = get_llm_client()
    return LLMService(client)

@lru_cache()
def get_solver_factory() -> SolverFactory:
    return SolverFactory()

@lru_cache()
def get_verifier() -> EquilibriumVerifier:
    return EquilibriumVerifier()

@lru_cache()
def get_analyzer() -> Analyzer:
    return Analyzer(
        llm_service=get_llm_service(),
        solver_factory=get_solver_factory(),
        verifier=get_verifier()
    )

@lru_cache()
def get_session_store() -> SessionStore:
    return SessionStore(ttl_minutes=60)
    