"""
API routes for game theory analysis.
"""

import asyncio
import re
import uuid
from typing import Any, Dict, List, Optional

ANALYZE_TIMEOUT_SECONDS = 300

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from backend.src.api.dependencies import get_analyzer, get_provider, get_session_store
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
    PlayerInfo,
    Solution,
    Visualization,
    Equilibrium,
)
from backend.src.api.visualization_builder import build_visualizations, build_visualizations_async
from backend.src.llm.payoff_extractor import LLMPayoffExtractor
from backend.src.utils.sanitize import validate_scenario_safety

router = APIRouter(prefix="/analyze", tags=["Analysis"])

# Get rate limits configuration
rate_limits = get_rate_limits()

_USER_FRIENDLY_ERRORS = {
    "Not enough detail to analyze": (
        "There isn't enough detail to analyze this yet. Describe who is deciding, what each of "
        "them can do, and what each outcome is worth to each side (numbers or rough rankings), "
        "for example: 'If we both cut prices we each make $2M; if only I cut, I make $6M and they make $1M.'"
    ),
    "Game must have at least 2 players": (
        "This doesn't look like a strategic decision between two or more parties. Wraith analyzes "
        "situations where each side's best choice depends on what the others do, such as negotiations, "
        "pricing, auctions or shared costs."
    ),
    "Cannot build PayoffMatrix": (
        "We couldn't extract a complete payoff structure from this scenario. "
        "Try describing payoffs more explicitly using the format: "
        "'If Alice cooperates and Bob defects, Alice gets 0 and Bob gets 5.' "
        "Make sure to specify payoffs for all combinations of actions."
    ),
    "No equilibrium found": (
        "The solver couldn't find a stable equilibrium (a point where no player wants to change). "
        "This may happen when: (1) the game only has mixed-strategy equilibria, "
        "(2) payoffs are incomplete or inconsistent, or "
        "(3) the game type was misclassified. "
        "Try specifying clearer payoffs or simplifying the scenario."
    ),
    "No solver registered": (
        "This scenario mapped to a game type that doesn't have a dedicated solver yet. "
        "Supported game types include: bargaining (salary negotiations), prisoner's dilemma, "
        "coordination games, auctions, and sequential games (like ultimatum). "
        "Try rephrasing to match one of these structures."
    ),
    "Inference timeout": (
        "The AI model took too long to respond. "
        "Please try again in a moment. On slower hardware, try a shorter scenario or set WRAITH_INFERENCE_TIMEOUT (default 300s)."
    ),
    "LLM provider unavailable": (
        "The AI service is temporarily unavailable. "
        "Please try again in a few minutes."
    ),
    "LLM returned invalid": (
        "The AI model returned an unexpected response. "
        "Please try again — results may vary between attempts."
    ),
    "Bargaining requires outside_options": (
        "This looks like a negotiation but we couldn't identify the fallback options (BATNAs). "
        "A BATNA (best alternative to negotiated agreement) is what each party gets if no deal is reached. "
        "Try specifying: 'If no agreement, I keep my current job at $50k.'"
    ),
    "must have at least 2 players": (
        "Game theory analysis requires at least 2 decision-makers (players). "
        "Make sure your scenario describes multiple parties with different interests."
    ),
    "Maximum 5 players supported": (
        "The analysis currently supports up to 5 players. "
        "Try focusing on the key decision-makers in your scenario."
    ),
}


_USER_INPUT_ERRORS = ("Not enough detail to analyze", "Game must have at least 2 players")


def _humanize_error(raw: str) -> str:
    """Map internal error messages to user-friendly descriptions."""
    for key, friendly in _USER_FRIENDLY_ERRORS.items():
        if key in raw:
            return friendly
    if len(raw) > 200:
        return "Analysis encountered an internal error. Please try rephrasing your scenario."
    return raw


_SECTION_MAP: Dict[str, str] = {
    "situation summary": "summary",
    "situation overview": "summary",
    "summary": "summary",
    "recommended action": "action",
    "recommended actions": "action",
    "action": "action",
    "what you should do": "action",
    "opponent's perspective": "opponent_perspective",
    "opponent perspective": "opponent_perspective",
    "opponents perspective": "opponent_perspective",
    "the other party": "opponent_perspective",
    "expected outcome": "outcome",
    "outcome": "outcome",
    "expected result": "outcome",
    "key insights": "insights",
    "insights": "insights",
    "important caveats": "caveats",
    "caveats": "caveats",
    "caveats and assumptions": "caveats",
}


def _parse_explanation_sections(text: str) -> Dict[str, str]:
    """Parse markdown explanation with ## headers into a structured dict.

    Maps headers like '## Situation Summary' to keys like 'summary'.
    Unrecognised sections are appended to the last known key.
    """
    sections: Dict[str, str] = {}
    current_key: Optional[str] = None
    buf: list[str] = []

    for line in (text or "").splitlines():
        header_match = re.match(r"^##\s+(.+)$", line)
        if header_match:
            # Flush previous section
            if current_key is not None:
                sections[current_key] = "\n".join(buf).strip()
            heading = header_match.group(1).strip().lower()
            current_key = _SECTION_MAP.get(heading, current_key)
            buf = []
        else:
            buf.append(line)

    # Flush last section
    if current_key is not None:
        sections[current_key] = "\n".join(buf).strip()

    # If no sections were parsed (LLM didn't use ## headers), put everything in summary
    if not sections and text and text.strip():
        sections["summary"] = text.strip()

    return sections


async def _format_response(result: AnalysisResult, provider: Any = None) -> AnalysisResponse:
    """Convert internal AnalysisResult to external AnalysisResponse. provider is used for model_used in metadata."""

    if not result.success and result.error_message:
        from fastapi import HTTPException
        # Problems with the scenario itself are 422 (the frontend retries 5xx, which would
        # just repeat the same answer at the cost of more AI calls)
        input_problem = any(key in result.error_message for key in _USER_INPUT_ERRORS)
        raise HTTPException(
            status_code=422 if input_problem else 500,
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
            # Auction results carry bids in `payoffs` (the bid chart reads them there)
            is_auction = getattr(eq, "equilibrium_type", "") == "bayesian_nash"
            solution_response_outcome = (
                f"Equilibrium bids: {eq.payoffs}" if is_auction else f"Expected payoffs: {eq.payoffs}"
            )
            solution_response_probability = getattr(eq, "success_probability", None)
        elif result.solution.bargaining_solution:
            bs = result.solution.bargaining_solution
            equilibrium_response = Equilibrium(
                strategies={},
                payoffs=bs.equilibrium_split,
                type="bargaining_solution",
            )
            # Human-readable strategy: avoid raw dict; split details are in equilibrium.payoffs
            vals = list(bs.equilibrium_split.values()) if bs.equilibrium_split else []
            if len(vals) == 2 and abs(vals[0] - vals[1]) < 1e-9:
                solution_response_strategy = "Accept an equal split."
            else:
                solution_response_strategy = "Accept the proposed split."
            # User-friendly outcome text instead of "Total surplus: X, Deal reached: True"
            if bs.deal_reached:
                surplus_str = str(int(bs.total_surplus)) if abs(bs.total_surplus - round(bs.total_surplus)) < 1e-9 else f"{bs.total_surplus:.1f}"
                solution_response_outcome = f"Both parties gain from this deal. The total value created is {surplus_str}."
            else:
                solution_response_outcome = "No deal is possible — both parties are better off with their backup options."
            if getattr(bs, "terms", None):
                # e.g. the agreement price in a price negotiation
                solution_response_outcome = f"{bs.terms} {solution_response_outcome}"
            solution_response_probability = 1.0 if bs.deal_reached else 0.0

    solution_response = Solution(
        recommended_strategy=solution_response_strategy,
        expected_outcome=solution_response_outcome,
        success_probability=solution_response_probability,
        equilibrium=equilibrium_response if equilibrium_response else Equilibrium(
            strategies={}, payoffs={}, type="none"
        ),
    )

    # Extract assumption strings from the assumption objects.
    # Each assumption may be a dict with assumption/impact/if_wrong or a plain string.
    # Format as clean prose: short sentences, no parenthetical labels like "Impact:" or "If wrong:".
    assumptions_list = []
    for item in (result.assumptions or []):
        if isinstance(item, dict) and "assumption" in item:
            base = item["assumption"].strip()
            impact = (item.get("impact") or "").strip()
            if_wrong = (item.get("if_wrong") or "").strip()
            if impact and if_wrong:
                assumptions_list.append(
                    f"{base} This affects the recommendation by {impact.lower().rstrip('.')}. "
                    f"If this assumption is incorrect, {if_wrong.lower().rstrip('.')}."
                )
            elif impact:
                assumptions_list.append(
                    f"{base} This affects the recommendation by {impact.lower().rstrip('.')}."
                )
            elif if_wrong:
                assumptions_list.append(
                    f"{base} If this assumption is incorrect, {if_wrong.lower().rstrip('.')}."
                )
            else:
                assumptions_list.append(base)
        elif isinstance(item, str):
            assumptions_list.append(item)
    
    sections = _parse_explanation_sections(result.explanation or "")
    explanation_response = Explanation(
        summary=sections.get("summary", ""),
        action=sections.get("action", ""),
        opponent_perspective=sections.get("opponent_perspective", ""),
        outcome=sections.get("outcome", ""),
        insights=sections.get("insights", ""),
        caveats=sections.get("caveats", ""),
        assumptions=assumptions_list,
    )

    interactive_params_response: Dict[str, InteractiveParam] = {}
    for param_dict in result.adjustable_parameters:
        if not isinstance(param_dict, dict):
            continue
        # Accept both canonical keys and LLM-emitted keys
        if all(k in param_dict for k in ["current", "min", "max", "step", "label"]):
            interactive_params_response[param_dict["label"]] = InteractiveParam(**param_dict)
        elif "parameter" in param_dict and "current_value" in param_dict:
            # Map LLM-emitted schema to InteractiveParam schema
            # Key by parameter name (round-trips to refine endpoint);
            # use human-readable label for display.
            reasonable_range = param_dict.get("reasonable_range", {})
            param_key = param_dict["parameter"]
            display_label = param_dict.get("label", param_key)
            current = param_dict["current_value"]
            if isinstance(current, (int, float)):
                min_val = reasonable_range.get("min", current * 0.5) if isinstance(reasonable_range, dict) else current * 0.5
                max_val = reasonable_range.get("max", current * 1.5) if isinstance(reasonable_range, dict) else current * 1.5
                step_val = reasonable_range.get("step", (max_val - min_val) / 10) if isinstance(reasonable_range, dict) else (max_val - min_val) / 10
                interactive_params_response[param_key] = InteractiveParam(
                    current=float(current),
                    min=float(min_val),
                    max=float(max_val),
                    step=float(step_val),
                    label=display_label,
                )

    llm_extractor = LLMPayoffExtractor(provider) if provider is not None else None
    visualization_response = await build_visualizations_async(
        classification_name=result.classification.primary_classification
        if result.classification else "unknown",
        context=result.game_context,
        solution=result.solution,
        llm_extractor=llm_extractor,
    )

    model_used = provider.active_model if (provider is not None and hasattr(provider, "active_model")) else "Qwen3-4B-Instruct-2507-F16.gguf"
    solver_md = getattr(result.solution, "metadata", None) if result.solution else None
    metadata_response = Metadata(
        processing_time_ms=int(result.total_time_ms),
        model_used=model_used,
        verification_passed=result.verification.is_valid if result.verification else False,
        verification_status=getattr(result.verification, "status", None).value if hasattr(getattr(result.verification, "status", None), "value") else "unknown",
        verification_scope=getattr(result.verification, "scope", "") if result.verification else "",
        verification_was_checked=getattr(result.verification, "was_actually_checked", False) if result.verification else False,
        solver_type=solver_md.solver_type if solver_md else "deterministic",
        solver_note=solver_md.fallback_reason if solver_md and solver_md.solver_type == "llm_fallback" else None,
    )

    # Collect all warnings from various sources
    all_warnings: List[str] = []

    # Add warnings from the analysis result itself
    if result.warnings:
        all_warnings.extend(result.warnings)

    # Add coercion warnings from game context (e.g., BATNA values that were coerced)
    if result.game_context and hasattr(result.game_context, 'coercion_warnings'):
        all_warnings.extend(result.game_context.coercion_warnings)

    # Payoffs corrected by the post-parse check against the scenario text
    if result.game_context and getattr(result.game_context, "parse_corrections", None):
        all_warnings.extend(result.game_context.parse_corrections)

    # Expose player id and display name for recommendation labels
    players_response: Optional[List[PlayerInfo]] = None
    if result.game_context and getattr(result.game_context, "players", None):
        players_response = [
            PlayerInfo(id=p.id, name=getattr(p, "label", None) or p.id)
            for p in result.game_context.players
        ]

    return AnalysisResponse(
        analysis_id=result.session_id,
        classification=classification_response,
        solution=solution_response,
        explanation=explanation_response,
        interactive_params=interactive_params_response,
        visualization=visualization_response,
        metadata=metadata_response,
        warnings=all_warnings,
        players=players_response,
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
    provider: Any = Depends(get_provider),
) -> JSONResponse:
    """Analyze a game theory scenario."""
    scenario = analyze_request.scenario or ""
    is_safe, safety_warnings = validate_scenario_safety(scenario)
    if not is_safe:
        raise HTTPException(
            status_code=400,
            detail="Your scenario contains patterns we can't process. Please rephrase and try again.",
        )
    try:
        analysis_result = await asyncio.wait_for(
            analyzer.analyze(scenario),
            timeout=ANALYZE_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Analysis took too long. Try a shorter scenario or try again later.",
        )
    session_store.save(analysis_result)
    formatted = await _format_response(analysis_result, provider)
    return JSONResponse(content=formatted.model_dump(mode="json"))


def _cache_key(session_id: str) -> str:
    return f"analysis:{session_id}"


def _validate_session_id(session_id: str) -> None:
    """Raise 400 if session_id is not a valid UUID."""
    try:
        uuid.UUID(session_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID format.",
        )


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
    _validate_session_id(session_id)
    cached = cache.get(_cache_key(session_id))
    if cached is not None:
        return JSONResponse(content=cached)
    analysis_result = session_store.get(session_id)
    if not analysis_result:
        raise SessionNotFoundError("Session not found")
    formatted = await _format_response(analysis_result)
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
    provider: Any = Depends(get_provider),
) -> JSONResponse:
    """
    Refine an analysis with updated parameters.
    Re-runs the analysis from the solving step with new parameters.
    Invalidates cached GET response for this session.
    """
    _validate_session_id(session_id)
    previous_result = session_store.get(session_id)
    if not previous_result:
        raise SessionNotFoundError("Session not found")

    try:
        refined_result = await asyncio.wait_for(
            analyzer.refine(session_id, refine_request.param_adjustments),
            timeout=ANALYZE_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Re-analysis took too long. Please try again later.",
        )
    session_store.save(refined_result)
    cache.delete(_cache_key(session_id))
    formatted = await _format_response(refined_result, provider)
    return JSONResponse(content=formatted.model_dump(mode="json"))
