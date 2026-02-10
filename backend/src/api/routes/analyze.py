"""
API routes for game theory analysis.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from backend.src.api.dependencies import get_analyzer, get_session_store
from backend.src.api.middleware import SessionNotFoundError, limiter, get_rate_limits
from backend.src.utils.cache import TTL_ANALYSIS_RESULT, get_analysis_cache
from backend.src.core.analyzer import AnalysisResult
from backend.src.models.requests import AnalyzeRequest, RefineRequest
from backend.src.models.responses import (
    AnalysisResponse,
    Classification,
    ErrorResponse,
    Explanation,
    InteractiveParam,
    Metadata,
    Solution,
    Visualization,
    Equilibrium,
)
from backend.src.api.visualization_builder import build_visualizations

router = APIRouter(prefix="/analyze", tags=["Analysis"])

# Get rate limits configuration
rate_limits = get_rate_limits()

_USER_FRIENDLY_ERRORS = {
    "Cannot build PayoffMatrix": (
        "We couldn't extract a complete payoff structure from this scenario. "
        "Try describing payoffs more explicitly, e.g., "
        "'If Alice cooperates and Bob defects, Alice gets 0 and Bob gets 5.'"
    ),
    "No equilibrium found": (
        "The solver couldn't find a stable equilibrium for this scenario. "
        "This may mean the game structure is unusual — try simplifying the scenario."
    ),
    "No solver registered": (
        "This scenario mapped to a game type we don't have a solver for yet. "
        "Try rephrasing to fit a more standard game structure."
    ),
    "LLM returned invalid": (
        "The AI model returned an unexpected response. "
        "Please try again — results may vary between attempts."
    ),
    "Inference timeout": (
        "The AI model took too long to respond. "
        "Please try again in a moment."
    ),
}


def _humanize_error(raw: str) -> str:
    """Map internal error messages to user-friendly descriptions."""
    for key, friendly in _USER_FRIENDLY_ERRORS.items():
        if key in raw:
            return friendly
    if len(raw) > 200:
        return "Analysis encountered an internal error. Please try rephrasing your scenario."
    return raw


def _format_response(result: AnalysisResult) -> AnalysisResponse:
    """Convert internal AnalysisResult to external AnalysisResponse."""

    if not result.success and result.error_message:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=500,
            detail=_humanize_error(result.error_message),
        )

    classification_response = Classification(
        primary_classification=result.classification.primary_classification
        if result.classification else "unknown",
        confidence=result.classification.confidence if result.classification else 0.0,
        reasoning=result.classification.reasoning if result.classification else "",
    )

    equilibrium_response: Optional[Equilibrium] = None
    solution_response_strategy: str = "No recommendation"
    solution_response_outcome: str = "Unknown outcome"
    solution_response_probability: Optional[float] = None

    if result.solution:
        if result.solution.equilibrium:
            eq = result.solution.equilibrium
            equilibrium_response = Equilibrium(
                strategies=eq.strategies,
                payoffs=eq.payoffs,
                type=getattr(eq, "equilibrium_type", "nash"),
            )
            solution_response_strategy = eq.strategies.get(
                result.game_context.players[0].id if result.game_context and result.game_context.players else "player_1", ""
            )
            solution_response_outcome = f"Expected payoffs: {eq.payoffs}"
            solution_response_probability = getattr(eq, "success_probability", None)
        elif result.solution.bargaining_solution:
            bs = result.solution.bargaining_solution
            equilibrium_response = Equilibrium(
                strategies={},
                payoffs=bs.equilibrium_split,
                type="bargaining_solution",
            )
            solution_response_strategy = f"Split: {bs.equilibrium_split}"
            solution_response_outcome = f"Total surplus: {bs.total_surplus}, Deal reached: {bs.deal_reached}"
            solution_response_probability = 1.0 if bs.deal_reached else 0.0

    solution_response = Solution(
        recommended_strategy=solution_response_strategy,
        expected_outcome=solution_response_outcome,
        success_probability=solution_response_probability,
        equilibrium=equilibrium_response if equilibrium_response else Equilibrium(
            strategies={}, payoffs={}, type="none"
        ),
    )

    # Extract assumption strings from the assumption objects
    # Each assumption may be a dict with 'assumption' key or a plain string
    assumptions_list = []
    for item in (result.assumptions or []):
        if isinstance(item, dict) and "assumption" in item:
            assumptions_list.append(item["assumption"])
        elif isinstance(item, str):
            assumptions_list.append(item)
    
    explanation_response = Explanation(
        reasoning=result.explanation if result.explanation else "",
        tradeoffs="",  # Analyzer currently does not generate tradeoffs
        assumptions=assumptions_list,
    )

    interactive_params_response: Dict[str, InteractiveParam] = {}
    for param_dict in result.adjustable_parameters:
        if isinstance(param_dict, dict) and all(k in param_dict for k in ["current", "min", "max", "step", "label"]):
            interactive_params_response[param_dict["label"]] = InteractiveParam(**param_dict)

    visualization_response = build_visualizations(
        classification_name=result.classification.primary_classification
        if result.classification else "unknown",
        context=result.game_context,
        solution=result.solution,
    )

    metadata_response = Metadata(
        processing_time_ms=int(result.total_time_ms),
        model_used="qwen2.5:8b",  # Placeholder, ideally from LLMService config
        verification_passed=result.verification.is_valid if result.verification else False,
    )

    return AnalysisResponse(
        analysis_id=result.session_id,
        classification=classification_response,
        solution=solution_response,
        explanation=explanation_response,
        interactive_params=interactive_params_response,
        visualization=visualization_response,
        metadata=metadata_response,
    )


@router.post(
    "/",
    response_model=AnalysisResponse,
    responses={500: {"model": ErrorResponse, "description": "Analysis Failed"}},
)
@limiter.limit(rate_limits["analyze"])
async def analyze_scenario(
    request: Request,
    response: Response,
    analyze_request: AnalyzeRequest,
    analyzer: Any = Depends(get_analyzer),
    session_store: Any = Depends(get_session_store),
) -> JSONResponse:
    """Analyze a game theory scenario."""
    analysis_result = await analyzer.analyze(analyze_request.scenario)
    session_store.save(analysis_result)
    formatted = _format_response(analysis_result)
    return JSONResponse(content=formatted.model_dump(mode="json"))


def _cache_key(session_id: str) -> str:
    return f"analysis:{session_id}"


@router.get(
    "/{session_id}",
    response_model=AnalysisResponse,
    responses={404: {"model": ErrorResponse, "description": "Session Not Found"}},
)
@limiter.limit(rate_limits["default"])
async def get_analysis(
    session_id: str,
    request: Request,
    response: Response,
    session_store: Any = Depends(get_session_store),
    cache: Any = Depends(get_analysis_cache),
) -> JSONResponse:
    """
    Retrieve a previous analysis by session ID.
    Returns 404 if session not found or expired.
    Responses are cached for 1 hour; cache is invalidated on refine.
    """
    cached = cache.get(_cache_key(session_id))
    if cached is not None:
        return JSONResponse(content=cached)
    analysis_result = session_store.get(session_id)
    if not analysis_result:
        raise SessionNotFoundError("Session not found")
    formatted = _format_response(analysis_result)
    response_dict = formatted.model_dump(mode="json")
    cache.set(_cache_key(session_id), response_dict, TTL_ANALYSIS_RESULT)
    return JSONResponse(content=response_dict)


@router.post(
    "/{session_id}/refine",
    response_model=AnalysisResponse,
    responses={404: {"model": ErrorResponse, "description": "Session Not Found"}},
)
@limiter.limit(rate_limits["analyze"])
async def refine_analysis(
    session_id: str,
    request: Request,
    response: Response,
    refine_request: RefineRequest,
    analyzer: Any = Depends(get_analyzer),
    session_store: Any = Depends(get_session_store),
    cache: Any = Depends(get_analysis_cache),
) -> JSONResponse:
    """
    Refine an analysis with updated parameters.
    Re-runs the analysis from the solving step with new parameters.
    Invalidates cached GET response for this session.
    """
    previous_result = session_store.get(session_id)
    if not previous_result:
        raise SessionNotFoundError("Session not found")

    refined_result = await analyzer.refine(session_id, refine_request.param_adjustments)
    session_store.save(refined_result)
    cache.delete(_cache_key(session_id))
    formatted = _format_response(refined_result)
    return JSONResponse(content=formatted.model_dump(mode="json"))
