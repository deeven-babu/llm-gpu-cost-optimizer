import re


TASK_KEYWORDS = {
    "coding": (
        "code",
        "python",
        "javascript",
        "function",
        "bug",
        "api",
        "sql",
        "debug",
        "program",
    ),

    "reasoning": (
        "why",
        "analyze",
        "compare",
        "reason",
        "step by step",
        "tradeoff",
        "design",
        "architecture",
    ),

    "summarization": (
        "summarize",
        "summary",
        "tldr",
        "key points",
        "condense",
    ),

    "creative": (
        "write a story",
        "creative",
        "poem",
        "brainstorm",
        "imagine",
        "slogan",
    ),
}


QUALITY_LEVELS = {
    "LOW": 35,
    "MEDIUM": 65,
    "HIGH": 90,
}


TASK_DIFFICULTY = {
    "simple": 0,
    "summarization": 5,
    "creative": 10,
    "coding": 18,
    "reasoning": 20,
}


def _quality_label(quality):
    if quality < 50:
        return "LOW"

    if quality < 85:
        return "MEDIUM"

    return "HIGH"


def _resolve_quality(
    task_type,
    complexity_score,
    requested_quality,
):
    default_quality = {
        "simple": 70,
        "summarization": 75,
        "coding": 85,
        "creative": 85,
        "reasoning": 90,
    }[task_type]

    if complexity_score >= 70:
        default_quality = max(
            default_quality,
            90,
        )

    if requested_quality is None:
        quality = default_quality

    elif (
        isinstance(requested_quality, str)
        and requested_quality.strip().upper()
        in QUALITY_LEVELS
    ):
        quality = QUALITY_LEVELS[
            requested_quality.strip().upper()
        ]

    else:
        try:
            quality = int(requested_quality)

        except (TypeError, ValueError):
            quality = default_quality

    quality = max(
        0,
        min(100, quality),
    )

    return quality, _quality_label(quality)


def calculate_required_capability(
    complexity_score,
    quality,
    task_type,
):
    """
    Calculate required model capability.

    Formula:

        Complexity  = 50%
        Quality     = 35%
        Task type   = 15%
    """

    complexity_component = (
        max(
            0,
            min(
                100,
                float(complexity_score),
            ),
        )
        * 0.50
    )

    quality_component = (
        max(
            0,
            min(
                100,
                float(quality),
            ),
        )
        * 0.35
    )

    task_component = (
        TASK_DIFFICULTY.get(
            task_type,
            0,
        )
        * 0.15
    )

    capability = (
        complexity_component
        + quality_component
        + task_component
    )

    return round(
        max(
            0,
            min(
                100,
                capability,
            ),
        )
    )


def _estimate_output_tokens(
    input_tokens,
    task_type,
    complexity_score,
):
    """
    Estimate generated output tokens.

    This is a deterministic simulator estimate,
    not an actual tokenizer measurement.
    """

    multipliers = {
        "simple": 1.20,
        "summarization": 0.80,
        "creative": 1.60,
        "coding": 1.80,
        "reasoning": 1.50,
    }

    multiplier = multipliers.get(
        task_type,
        1.20,
    )

    complexity_factor = (
        1
        + (
            max(
                0,
                min(
                    100,
                    complexity_score,
                ),
            )
            / 100
        )
        * 0.35
    )

    estimate = (
        input_tokens
        * multiplier
        * complexity_factor
    )

    return max(
        1,
        int(round(estimate)),
    )


def analyze_prompt(
    prompt,
    required_quality=None,
):
    """
    Analyze a prompt and estimate:

    - input tokens
    - output tokens
    - complexity
    - task type
    - quality
    - required capability
    """

    text = str(
        prompt or ""
    ).strip()

    words = re.findall(
        r"\b[\w'-]+\b",
        text,
    )

    lower_text = text.lower()

    # ---------------------------------------------------------
    # INPUT TOKENS
    # ---------------------------------------------------------

    input_token_estimate = max(
        1,
        int(
            len(text.split())
            * 1.3
        ),
    )

    # ---------------------------------------------------------
    # TASK TYPE
    # ---------------------------------------------------------

    task_type = "simple"

    for candidate in (
        "coding",
        "reasoning",
        "summarization",
        "creative",
    ):
        if any(
            keyword in lower_text
            for keyword in TASK_KEYWORDS[
                candidate
            ]
        ):
            task_type = candidate
            break

    # ---------------------------------------------------------
    # COMPLEXITY
    # ---------------------------------------------------------

    reasoning_terms = (
        "why",
        "analyze",
        "compare",
        "tradeoff",
        "because",
        "evaluate",
        "justify",
    )

    coding_terms = (
        "code",
        "function",
        "python",
        "api",
        "debug",
        "sql",
        "implement",
    )

    algorithm_terms = (
        "algorithm",
        "complexity",
        "optimize",
        "architecture",
        "edge case",
        "performance",
    )

    step_markers = (
        "step by step",
        "first",
        "then",
        "finally",
        "requirements",
        "tradeoffs",
    )

    constraint_terms = (
        "must",
        "should",
        "without",
        "constraint",
        "limit",
        "compatible",
        "handle",
    )

    instruction_count = len(
        re.findall(
            r"\b(?:write|explain|create|list|describe|"
            r"design|calculate|compare|show|implement|return)\b",
            lower_text,
        )
    )

    question_count = text.count("?")

    score = (
        len(words) * 2
        + min(
            20,
            len(text) // 120,
        )
    )

    score += (
        12
        if any(
            term in lower_text
            for term in reasoning_terms
        )
        else 0
    )

    score += (
        10
        if any(
            term in lower_text
            for term in coding_terms
        )
        else 0
    )

    score += (
        10
        if any(
            term in lower_text
            for term in algorithm_terms
        )
        else 0
    )

    score += (
        10
        if any(
            marker in lower_text
            for marker in step_markers
        )
        else 0
    )

    score += (
        8
        if any(
            term in lower_text
            for term in constraint_terms
        )
        else 0
    )

    score += min(
        15,
        instruction_count * 3
        + question_count * 3,
    )

    score += min(
        12,
        len(
            re.findall(
                r"[,;]",
                text,
            )
        )
        * 3,
    )

    # ---------------------------------------------------------
    # Heuristic score (kept as deterministic fallback when
    # scikit-learn is unavailable).
    # ---------------------------------------------------------

    heuristic_score = max(
        0,
        min(
            100,
            score,
        ),
    )

    def _heuristic_label(value):
        if value <= 39:
            return "LOW"

        if value <= 69:
            return "MEDIUM"

        return "HIGH"

    # ---------------------------------------------------------
    # COMPLEXITY CLASSIFICATION (ML)
    #
    # A trained TF-IDF + LogisticRegression text classifier
    # classifies the prompt into LOW / MEDIUM / HIGH. The
    # heuristic scorer above is only used when scikit-learn
    # is not installed, so the analyzer never breaks.
    # ---------------------------------------------------------

    complexity_score = heuristic_score
    complexity = _heuristic_label(heuristic_score)
    ml_confidence = None
    complexity_method = "heuristic"

    try:

        from .ml_complexity import classify_complexity

        ml_result = classify_complexity(text)

        complexity_score = ml_result["score"]
        complexity = ml_result["label"]
        ml_confidence = ml_result["confidence"]
        complexity_method = "ml"

    except ImportError:

        # scikit-learn missing: heuristic fallback already set.

        pass

    complexity_label = complexity

    # ---------------------------------------------------------
    # QUALITY
    # ---------------------------------------------------------

    quality, quality_label = _resolve_quality(
        task_type,
        complexity_score,
        required_quality,
    )

    # ---------------------------------------------------------
    # REQUIRED CAPABILITY
    # ---------------------------------------------------------

    required_capability = calculate_required_capability(
        complexity_score,
        quality,
        task_type,
    )

    # ---------------------------------------------------------
    # OUTPUT TOKENS
    # ---------------------------------------------------------

    output_token_estimate = _estimate_output_tokens(
        input_token_estimate,
        task_type,
        complexity_score,
    )

    # ---------------------------------------------------------
    # FINAL RESULT
    # ---------------------------------------------------------

    return {
        "input_token_estimate": input_token_estimate,

        "output_token_estimate": output_token_estimate,

        "token_estimate": (
            input_token_estimate
            + output_token_estimate
        ),

        "complexity_score": complexity_score,

        "complexity": complexity,

        "complexity_label": complexity_label,

        "ml_confidence": ml_confidence,

        "complexity_method": complexity_method,

        "task_type": task_type,

        "quality": quality_label,

        "required_quality": quality,

        "required_capability": required_capability,
    }