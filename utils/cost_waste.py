"""
Cost Waste Detector — Phase 12

Analyzes requests for potential over-provisioning using the EXISTING
router/model capability definitions. This is an analytics/intelligence
layer that reuses existing routing and cost logic.

A request is potentially over-provisioned when the selected model
provides substantially more capability than the request requires AND
a cheaper capable model exists.
"""

from .models import get_all_models, resolve_model_capability
from .router import select_model
from .cost import calculate_cost_breakdown
from .analyzer import calculate_required_capability


# Optimization status constants
STATUS_RIGHT_SIZED = "right_sized"
STATUS_POTENTIAL_WASTE = "potential_waste"
STATUS_CACHE_OPTIMIZED = "cache_optimized"
STATUS_ROUTING_INCONSISTENCY = "routing_inconsistency"
STATUS_UNKNOWN = "unknown"


def _get_cheapest_capable_model(required_capability):
    """
    Find the cheapest model whose capability >= required_capability.
    Reuses the existing router logic.
    """
    try:
        result = select_model(required_capability)
        return {
            "model": result["selected_model"],
            "tier": result["selected_tier"],
            "ollama_model": result["ollama_model"],
            "capability": result["capability"],
            "input_cost_per_1k": result["input_cost_per_1k"],
            "output_cost_per_1k": result["output_cost_per_1k"],
        }
    except (ValueError, TypeError):
        return None


def _extract_required_capability(request):
    """
    Extract or calculate required capability from request data.

    First checks if required_capability is directly available.
    Otherwise, calculates it from complexity, required_quality, and task_type
    using the existing calculate_required_capability function.
    """
    # Check if required_capability is directly available
    required_capability = request.get("required_capability")
    if required_capability is not None:
        try:
            return float(required_capability)
        except (TypeError, ValueError):
            pass

    # Calculate from existing fields
    complexity = request.get("complexity")
    required_quality = request.get("required_quality")
    task_type = request.get("task_type")

    if complexity is None or required_quality is None:
        return None

    try:
        result = calculate_required_capability(
            float(complexity),
            float(required_quality),
            task_type or "simple",
        )
        return result
    except Exception as e:
        # Log the exception for debugging
        import logging
        logging.error(f"Error calculating required capability: {e}")
        return None


def analyze_cost_waste(request):
    """
    Analyze a single request for potential cost waste.

    Uses existing request data and calculates optimization status.
    Does NOT duplicate existing routing/cost formulas.

    Args:
        request: dict with request data from database

    Returns:
        dict with optimization analysis
    """
    # Default result for unknown/missing data
    default_result = {
        "optimization_status": STATUS_UNKNOWN,
        "required_capability": None,
        "selected_capability": None,
        "selected_model": None,
        "selected_tier": None,
        "recommended_model": None,
        "recommended_tier": None,
        "recommended_ollama_model": None,
        "selected_cost": None,
        "recommended_cost": None,
        "potential_saving": None,
        "potential_saving_percent": None,
    }

    if not request:
        return default_result

    # Check for cache hit first - cache optimization is successful optimization
    if request.get("cache_hit"):
        return {
            **default_result,
            "optimization_status": STATUS_CACHE_OPTIMIZED,
            "required_capability": _extract_required_capability(request),
            "selected_model": request.get("selected_model"),
            "selected_tier": request.get("selected_tier"),
        }

    # Calculate required capability from existing fields
    required_capability = _extract_required_capability(request)
    if required_capability is None:
        return default_result

    # Get selected model info
    selected_model = request.get("selected_model")
    selected_tier = request.get("selected_tier")

    # Resolve selected capability from model registry
    selected_capability = None
    if selected_model:
        selected_capability = resolve_model_capability(selected_model)

    # If we can't resolve selected capability, return unknown
    if selected_capability is None:
        return {
            **default_result,
            "required_capability": required_capability,
            "selected_model": selected_model,
            "selected_tier": selected_tier,
        }

    # Check for routing inconsistency: selected model cannot handle requirement
    if selected_capability < required_capability:
        return {
            **default_result,
            "optimization_status": STATUS_ROUTING_INCONSISTENCY,
            "required_capability": required_capability,
            "selected_capability": selected_capability,
            "selected_model": selected_model,
            "selected_tier": selected_tier,
        }

    # Get the cheapest capable model (reuses existing router)
    recommended = _get_cheapest_capable_model(required_capability)
    if recommended is None:
        return {
            **default_result,
            "required_capability": required_capability,
            "selected_model": selected_model,
            "selected_tier": selected_tier,
            "selected_capability": selected_capability,
        }

    # Calculate costs using existing cost calculation
    input_tokens = request.get("input_tokens", 0) or 0
    output_tokens = request.get("output_tokens", 0) or 0

    try:
        selected_cost = calculate_cost_breakdown(
            selected_model or "large",
            input_tokens,
            output_tokens,
        )["total_cost"]
    except (ValueError, TypeError):
        selected_cost = None

    try:
        recommended_cost = calculate_cost_breakdown(
            recommended["model"],
            input_tokens,
            output_tokens,
        )["total_cost"]
    except (ValueError, TypeError):
        recommended_cost = None

    # Determine optimization status
    if selected_model and selected_model.lower() == recommended["model"].lower():
        # Already using the cheapest capable model
        optimization_status = STATUS_RIGHT_SIZED
        potential_saving = 0.0
        potential_saving_percent = 0.0
    elif selected_cost is not None and recommended_cost is not None and selected_cost > 0:
        # More expensive model selected when cheaper capable model exists
        optimization_status = STATUS_POTENTIAL_WASTE
        potential_saving = max(0, selected_cost - recommended_cost)
        potential_saving_percent = round(
            (potential_saving / selected_cost) * 100, 2
        )
    else:
        optimization_status = STATUS_RIGHT_SIZED
        potential_saving = 0.0
        potential_saving_percent = 0.0

    return {
        "optimization_status": optimization_status,
        "required_capability": required_capability,
        "selected_capability": selected_capability,
        "selected_model": selected_model,
        "selected_tier": selected_tier,
        "recommended_model": recommended["model"],
        "recommended_tier": recommended["tier"],
        "recommended_ollama_model": recommended["ollama_model"],
        "selected_cost": selected_cost,
        "recommended_cost": recommended_cost,
        "potential_saving": potential_saving,
        "potential_saving_percent": potential_saving_percent,
    }


def get_cost_waste_statistics(requests):
    """
    Aggregate cost waste statistics from a list of requests.

    Args:
        requests: list of request dicts from database

    Returns:
        dict with aggregated waste statistics
    """
    if not requests:
        return {
            "potential_waste_requests": 0,
            "estimated_avoidable_cost": 0.0,
            "average_potential_saving_percent": 0.0,
            "biggest_waste_pattern": None,
            "right_sized_count": 0,
            "cache_optimized_count": 0,
            "routing_inconsistency_count": 0,
            "total_analyzed": 0,
        }

    waste_requests = []
    right_sized_count = 0
    cache_optimized_count = 0
    routing_inconsistency_count = 0
    total_analyzed = 0

    # Track waste patterns by task type
    patterns = {}

    for req in requests:
        analysis = analyze_cost_waste(req)
        status = analysis["optimization_status"]

        if status == STATUS_UNKNOWN:
            continue

        total_analyzed += 1

        if status == STATUS_CACHE_OPTIMIZED:
            cache_optimized_count += 1
        elif status == STATUS_RIGHT_SIZED:
            right_sized_count += 1
        elif status == STATUS_ROUTING_INCONSISTENCY:
            routing_inconsistency_count += 1
        elif status == STATUS_POTENTIAL_WASTE:
            waste_requests.append(analysis)

            # Track pattern by task type
            task_type = req.get("task_type", "unknown")
            if task_type not in patterns:
                patterns[task_type] = {
                    "count": 0,
                    "total_saving_percent": 0.0,
                }
            patterns[task_type]["count"] += 1
            patterns[task_type]["total_saving_percent"] += (
                analysis.get("potential_saving_percent") or 0
            )

    # Calculate aggregates
    waste_count = len(waste_requests)
    total_avoidable = sum(
        (r.get("potential_saving") or 0) for r in waste_requests
    )
    avg_saving = (
        sum((r.get("potential_saving_percent") or 0) for r in waste_requests) / waste_count
        if waste_count > 0
        else 0.0
    )

    # Find biggest waste pattern
    biggest_pattern = None
    if patterns:
        top_pattern = max(patterns.items(), key=lambda x: x[1]["count"])
        biggest_pattern = {
            "label": top_pattern[0].title() if top_pattern[0] != "unknown" else "Other",
            "count": top_pattern[1]["count"],
            "average_saving_percent": round(
                top_pattern[1]["total_saving_percent"] / top_pattern[1]["count"], 2
            )
            if top_pattern[1]["count"] > 0
            else 0.0,
        }

    return {
        "potential_waste_requests": waste_count,
        "estimated_avoidable_cost": round(total_avoidable, 6),
        "average_potential_saving_percent": round(avg_saving, 2),
        "biggest_waste_pattern": biggest_pattern,
        "right_sized_count": right_sized_count,
        "cache_optimized_count": cache_optimized_count,
        "routing_inconsistency_count": routing_inconsistency_count,
        "total_analyzed": total_analyzed,
    }