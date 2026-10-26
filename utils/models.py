MODEL_REGISTRY = {
    # ---------------------------------------------------------
    # IMPORTANT:
    # These are SIMULATED economics for the hackathon project.
    # They are NOT real provider prices.
    #
    # Each tier maps to a REAL Ollama model name that is used
    # for actual local generation. The dollar figures remain
    # simulated hackathon economics ("Estimated / Simulated
    # Cost"), not real Ollama or provider API prices.
    #
    # All three tiers run on a single local laptop; no remote
    # or networked execution is involved. execution_node records
    # where each Ollama model runs for display purposes.
    # ---------------------------------------------------------

    "small": {
        "capability": 40,
        "quality": 70,

        # Routing tier + real Ollama identity
        "tier": "CHEAP",
        "ollama_model": "llama3.2:1b",
        "execution_node": "Local Laptop",

        # Token pricing
        "input_cost_per_1k": 0.03,
        "output_cost_per_1k": 0.06,

        # Simulated GPU/runtime economics
        "gpu_seconds_per_1k": 0.08,
        "gpu_cost_per_second": 0.0020,

        # Simulated server/infrastructure overhead
        "infrastructure_cost_per_request": 0.00002,

        "latency_multiplier": 1,
    },

    "medium": {
        "capability": 70,
        "quality": 85,

        # Routing tier + real Ollama identity
        "tier": "MEDIUM",
        "ollama_model": "llama3.2:3b",
        "execution_node": "Local Laptop",

        # Token pricing
        "input_cost_per_1k": 0.08,
        "output_cost_per_1k": 0.16,

        # Simulated GPU/runtime economics
        "gpu_seconds_per_1k": 0.16,
        "gpu_cost_per_second": 0.0025,

        # Simulated server/infrastructure overhead
        "infrastructure_cost_per_request": 0.00004,

        "latency_multiplier": 2,
    },

    "large": {
        "capability": 95,
        "quality": 95,

        # Routing tier + real Ollama identity
        "tier": "EXPENSIVE",
        "ollama_model": "deepseek-r1:7b",
        "execution_node": "Local Laptop",

        # Token pricing
        "input_cost_per_1k": 0.20,
        "output_cost_per_1k": 0.40,

        # Simulated GPU/runtime economics
        "gpu_seconds_per_1k": 0.30,
        "gpu_cost_per_second": 0.0030,

        # Simulated server/infrastructure overhead
        "infrastructure_cost_per_request": 0.00008,

        "latency_multiplier": 4,
    },
}


def get_model(name):
    """
    Return one model configuration by registry name.

    Example:
        get_model("small")
        get_model("medium")
        get_model("large")
    """

    normalized_name = str(name).strip().lower()

    if normalized_name not in MODEL_REGISTRY:
        raise ValueError(
            f"Unknown simulated model: {name}"
        )

    return {
        "model": normalized_name,
        **MODEL_REGISTRY[normalized_name],
    }


def get_all_models():
    """
    Return a copy of the complete model registry.
    """

    return {
        name: {
            **details
        }
        for name, details in MODEL_REGISTRY.items()
    }


def get_model_catalog():
    """
    Return a UI/API-friendly catalog containing:
    - registry model name
    - routing tier
    - real Ollama model
    - execution node
    - capability
    - quality
    """

    return [
        {
            "model": name,
            "tier": details["tier"],
            "ollama_model": details["ollama_model"],
            "execution_node": details["execution_node"],
            "capability": details["capability"],
            "quality": details["quality"],
        }
        for name, details in MODEL_REGISTRY.items()
    ]


def get_tier_for_model(name):
    """
    Return the routing tier for a registry model.

    Example:
        small  -> CHEAP
        medium -> MEDIUM
        large  -> EXPENSIVE
    """

    normalized_name = str(name).strip().lower()

    details = MODEL_REGISTRY.get(normalized_name)

    if details is None:
        raise ValueError(
            f"Unknown simulated model: {name}"
        )

    return details["tier"]


def get_ollama_model_for_model(name):
    """
    Return the real Ollama model corresponding
    to a registry model name.

    Example:
        small  -> llama3.2:1b
        medium -> llama3.2:3b
        large  -> deepseek-r1:7b
    """

    normalized_name = str(name).strip().lower()

    details = MODEL_REGISTRY.get(normalized_name)

    if details is None:
        raise ValueError(
            f"Unknown simulated model: {name}"
        )

    return details["ollama_model"]


def get_model_name_for_ollama_model(ollama_model):
    """
    Reverse lookup.

    Example:
        llama3.2:1b -> small
        llama3.2:3b -> medium
        deepseek-r1:7b -> large

    Returns None when no model matches.
    """

    normalized = str(
        ollama_model or ""
    ).strip().lower()

    for name, details in MODEL_REGISTRY.items():
        if details["ollama_model"].lower() == normalized:
            return name

    return None


def resolve_model_capability(model_reference):
    """
    Resolve capability from either:

    1. Registry model name
       "small", "medium", "large"

    OR

    2. Real Ollama model name
       "llama3.2:1b", "llama3.2:3b", "deepseek-r1:7b"

    Returns:
        capability number
        or None if the model cannot be resolved.
    """

    reference = str(
        model_reference or ""
    ).strip()

    # First try registry name.
    details = MODEL_REGISTRY.get(
        reference.lower()
    )

    if details is not None:
        return details["capability"]

    # Then try Ollama model name.
    registry_name = get_model_name_for_ollama_model(
        reference
    )

    if registry_name is not None:
        return MODEL_REGISTRY[registry_name][
            "capability"
        ]

    return None