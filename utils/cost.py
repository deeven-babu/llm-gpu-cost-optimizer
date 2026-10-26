from .models import get_model


def _tokens(value):
    """
    Convert token input to a safe non-negative number.
    """

    try:
        return max(
            0.0,
            float(value or 0),
        )

    except (
        TypeError,
        ValueError,
    ):

        raise ValueError(
            "Token counts must be numeric."
        )


def calculate_cost_breakdown(
    model_name,
    input_tokens,
    output_tokens,
):
    """
    Calculate complete simulated inference economics.

    Formula:

        Token Cost
          +
        GPU Cost
          +
        Infrastructure Cost
          =
        Total Cost
    """

    model = get_model(
        model_name
    )

    input_tokens = _tokens(
        input_tokens
    )

    output_tokens = _tokens(
        output_tokens
    )

    total_tokens = (
        input_tokens
        + output_tokens
    )

    # ---------------------------------------------------------
    # INPUT TOKEN COST
    # ---------------------------------------------------------

    input_cost = (
        input_tokens / 1000
    ) * model[
        "input_cost_per_1k"
    ]

    # ---------------------------------------------------------
    # OUTPUT TOKEN COST
    # ---------------------------------------------------------

    output_cost = (
        output_tokens / 1000
    ) * model[
        "output_cost_per_1k"
    ]

    # ---------------------------------------------------------
    # TOTAL TOKEN COST
    # ---------------------------------------------------------

    token_cost = (
        input_cost
        + output_cost
    )

    # ---------------------------------------------------------
    # GPU RUNTIME
    # ---------------------------------------------------------

    runtime_seconds = (
        total_tokens / 1000
    ) * model[
        "gpu_seconds_per_1k"
    ]

    # ---------------------------------------------------------
    # GPU COST
    # ---------------------------------------------------------

    gpu_cost = (
        runtime_seconds
        * model[
            "gpu_cost_per_second"
        ]
    )

    # ---------------------------------------------------------
    # SERVER / INFRASTRUCTURE COST
    # ---------------------------------------------------------

    if total_tokens > 0:

        infrastructure_cost = model[
            "infrastructure_cost_per_request"
        ]

    else:

        infrastructure_cost = 0.0

    # ---------------------------------------------------------
    # TOTAL
    # ---------------------------------------------------------

    total_cost = (
        token_cost
        + gpu_cost
        + infrastructure_cost
    )

    return {
        "input_tokens": round(
            input_tokens,
            2,
        ),

        "output_tokens": round(
            output_tokens,
            2,
        ),

        "total_tokens": round(
            total_tokens,
            2,
        ),

        "input_cost": round(
            input_cost,
            6,
        ),

        "output_cost": round(
            output_cost,
            6,
        ),

        "token_cost": round(
            token_cost,
            6,
        ),

        "runtime_seconds": round(
            runtime_seconds,
            6,
        ),

        "gpu_cost": round(
            gpu_cost,
            6,
        ),

        "infrastructure_cost": round(
            infrastructure_cost,
            6,
        ),

        "total_cost": round(
            total_cost,
            6,
        ),
    }


def calculate_cost(
    model_name,
    input_tokens,
    output_tokens=None,
):
    """
    Return total cost.

    If output_tokens is omitted, the supplied value
    is treated as total tokens and split equally
    for backward compatibility.
    """

    if output_tokens is None:

        total = _tokens(
            input_tokens
        )

        input_tokens = (
            total / 2
        )

        output_tokens = (
            total / 2
        )

    breakdown = calculate_cost_breakdown(
        model_name,
        input_tokens,
        output_tokens,
    )

    return breakdown[
        "total_cost"
    ]


def calculate_baseline_cost(
    input_tokens,
    output_tokens=None,
):
    """
    Baseline:

        Every request → Large
    """

    return calculate_cost(
        "large",
        input_tokens,
        output_tokens,
    )


def calculate_savings(
    baseline_cost,
    optimized_cost,
):
    """
    Calculate cost savings.
    """

    baseline = max(
        0.0,
        float(
            baseline_cost or 0
        ),
    )

    optimized = max(
        0.0,
        float(
            optimized_cost or 0
        ),
    )

    optimized = min(
        optimized,
        baseline,
    )

    savings = (
        baseline
        - optimized
    )

    savings_percentage = (
        savings
        / baseline
        * 100
        if baseline
        else 0.0
    )

    return {
        "optimized": round(
            optimized,
            6,
        ),

        "baseline": round(
            baseline,
            6,
        ),

        "savings": round(
            savings,
            6,
        ),

        "savings_percentage": round(
            savings_percentage,
            2,
        ),
    }