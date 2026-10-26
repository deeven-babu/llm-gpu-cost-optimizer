from .models import get_all_models


def select_model(
    required_capability_or_analysis
):
    """
    Select the cheapest model capable of
    satisfying the required capability.
    """

    # ---------------------------------------------------------
    # Accept either:
    #
    # select_model(65)
    #
    # OR
    #
    # select_model({
    #     "required_capability": 65
    # })
    # ---------------------------------------------------------

    if isinstance(
        required_capability_or_analysis,
        dict,
    ):

        if (
            "required_capability"
            not in required_capability_or_analysis
        ):
            raise ValueError(
                "Analysis must contain required_capability."
            )

        required_capability = (
            required_capability_or_analysis[
                "required_capability"
            ]
        )

    else:
        required_capability = (
            required_capability_or_analysis
        )

    try:
        required_capability = float(
            required_capability
        )

    except (
        TypeError,
        ValueError,
    ) as error:

        raise ValueError(
            "Required capability must be numeric."
        ) from error

    if (
        required_capability < 0
        or required_capability > 100
    ):
        raise ValueError(
            "Required capability must be between 0 and 100."
        )

    # ---------------------------------------------------------
    # Sort models by token economics.
    #
    # Small → cheapest
    # Medium → next
    # Large → most expensive
    # ---------------------------------------------------------

    candidates = sorted(
        get_all_models().items(),
        key=lambda item: (
            item[1]["input_cost_per_1k"]
            + item[1]["output_cost_per_1k"]
        ),
    )

    # ---------------------------------------------------------
    # Find cheapest capable model
    # ---------------------------------------------------------

    for name, details in candidates:

        if (
            details["capability"]
            >= required_capability
        ):

            model_name = name.title()

            reason = (
                f"{model_name} is the cheapest model "
                f"capable of meeting the required "
                f"capability of "
                f"{required_capability:g}."
            )

            return {
                "model": name,

                "selected_model": name,

                # Real Ollama identity (configuration-driven,
                # defined once in utils/models.py)
                "selected_tier": details["tier"],

                "ollama_model": details["ollama_model"],

                "execution_node": details["execution_node"],

                "quality": details["quality"],

                "capability": details[
                    "capability"
                ],

                "model_capability": details[
                    "capability"
                ],

                "input_cost_per_1k": details[
                    "input_cost_per_1k"
                ],

                "output_cost_per_1k": details[
                    "output_cost_per_1k"
                ],

                "required_capability":
                    required_capability,

                "routing_reason": reason,

                "reason": reason,

                "capability_satisfied": True,
            }

    # ---------------------------------------------------------
    # If capability > 95, Large is the highest model.
    # ---------------------------------------------------------

    large = get_all_models()["large"]

    reason = (
        f"No simulated model can meet "
        f"required capability "
        f"{required_capability:g}; Large is "
        f"the highest-capability fallback."
    )

    return {
        "model": "large",

        "selected_model": "large",

        # Real Ollama identity (configuration-driven,
        # defined once in utils/models.py)
        "selected_tier": large["tier"],

        "ollama_model": large["ollama_model"],

        "execution_node": large["execution_node"],

        "quality": large["quality"],

        "capability": large["capability"],

        "model_capability": large[
            "capability"
        ],

        "input_cost_per_1k": large[
            "input_cost_per_1k"
        ],

        "output_cost_per_1k": large[
            "output_cost_per_1k"
        ],

        "required_capability":
            required_capability,

        "routing_reason": reason,

        "reason": reason,

        "capability_satisfied": False,
    }