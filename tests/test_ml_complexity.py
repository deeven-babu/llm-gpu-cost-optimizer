"""
Tests for the ML complexity classifier, the router's
real Ollama model identity, and analyzer backward
compatibility.
"""

import app as app_module

from utils.analyzer import (
    analyze_prompt,
    calculate_required_capability,
)

from utils.cache import save_cached_response

from utils.database import get_recent_requests

from utils.ml_complexity import (
    classify_complexity,
    get_classifier,
    is_available,
)

from utils.models import resolve_model_capability

from utils.router import select_model


HIGH_PROMPT = (
    "Design and implement a Python API architecture. "
    "First compare algorithms, then explain complexity "
    "and performance. It must handle edge cases, "
    "constraints, compatibility, testing, and tradeoffs."
)


# =============================================================
# CLASSIFIER
# =============================================================

def test_classifier_loads_and_trains():

    assert is_available() is True

    pipeline = get_classifier()

    assert pipeline is not None

    assert hasattr(pipeline, "predict_proba")


def test_classifier_output_is_valid():

    result = classify_complexity(HIGH_PROMPT)

    assert result["label"] in ("LOW", "MEDIUM", "HIGH")

    assert 0 <= result["score"] <= 100

    assert 0 <= result["confidence"] <= 1

    probabilities = result["probabilities"]

    assert set(probabilities) == {"LOW", "MEDIUM", "HIGH"}

    assert (
        abs(
            sum(probabilities.values()) - 1.0
        )
        < 0.01
    )


def test_classifier_is_deterministic():

    first = classify_complexity(HIGH_PROMPT)

    second = classify_complexity(HIGH_PROMPT)

    assert first == second


def test_simple_prompt_tends_low():

    result = classify_complexity(
        "What is the capital of France?"
    )

    assert result["label"] == "LOW"

    assert result["score"] < 40


def test_moderate_prompt_tends_medium():

    result = classify_complexity(
        "Write a Python function that reverses a string."
    )

    assert result["label"] == "MEDIUM"

    assert 30 <= result["score"] < 70


def test_difficult_prompt_tends_high():

    result = classify_complexity(HIGH_PROMPT)

    assert result["label"] == "HIGH"

    assert result["score"] >= 70


# =============================================================
# ANALYZER INTEGRATION
# =============================================================

def test_analyzer_returns_ml_complexity_fields():

    result = analyze_prompt(HIGH_PROMPT)

    assert result["complexity"] == "HIGH"

    assert result["complexity_label"] == "HIGH"

    assert result["complexity_method"] == "ml"

    assert (
        result["ml_confidence"]
        is not None
    )

    assert 0 <= result["ml_confidence"] <= 1


def test_analyzer_api_still_working():

    result = analyze_prompt(
        "Explain why this API design is a tradeoff."
    )

    # Original keys preserved
    assert "input_token_estimate" in result
    assert "output_token_estimate" in result
    assert "token_estimate" in result
    assert "complexity_score" in result
    assert "complexity" in result
    assert "task_type" in result
    assert "quality" in result
    assert "required_quality" in result
    assert "required_capability" in result

    assert result["token_estimate"] == (
        result["input_token_estimate"]
        + result["output_token_estimate"]
    )

    assert result["task_type"] == "coding"


def test_analyzer_capability_consistent_with_ml_score():

    result = analyze_prompt(HIGH_PROMPT)

    expected = calculate_required_capability(
        result["complexity_score"],
        result["required_quality"],
        result["task_type"],
    )

    assert (
        result["required_capability"]
        == expected
    )


# =============================================================
# ROUTER IDENTITY
# =============================================================

def test_router_returns_real_ollama_models():

    expectations = {
        20: ("CHEAP", "llama3.2:1b", True),
        50: ("MEDIUM", "llama3.2:3b", True),
        80: ("EXPENSIVE", "deepseek-r1:7b", True),
        96: ("EXPENSIVE", "deepseek-r1:7b", False),
    }

    for (
        required_capability,
        (tier, ollama_model, satisfied),
    ) in expectations.items():

        result = select_model(required_capability)

        assert result["selected_tier"] == tier

        assert result["ollama_model"] == ollama_model

        assert (
            result["capability_satisfied"]
            is satisfied
        )

        assert result["reason"]


def test_model_capability_resolution():

    assert (
        resolve_model_capability("small")
        == 40
    )

    assert (
        resolve_model_capability("llama3.2:1b")
        == 40
    )

    assert (
        resolve_model_capability("deepseek-r1:7b")
        == 95
    )

    assert (
        resolve_model_capability("not-a-model")
        is None
    )


# =============================================================
# OPTIMIZE FLOW
# =============================================================

def test_optimize_reports_tier_and_model(
    client,
    monkeypatch,
):
    calls = {}

    def fake_generate(prompt, model=None):
        calls["model"] = model
        return "mocked response"

    monkeypatch.setattr(
        app_module,
        "generate_response",
        fake_generate,
    )

    response = client.post(
        "/api/optimize",
        json={
            "prompt": HIGH_PROMPT,
        },
    )

    payload = response.get_json()

    assert response.status_code == 200

    assert payload["success"] is True

    routing = payload["routing"]

    assert routing["selected_tier"] in (
        "CHEAP",
        "MEDIUM",
        "EXPENSIVE",
    )

    assert routing["ollama_model"] in (
        "llama3.2:1b",
        "llama3.2:3b",
        "deepseek-r1:7b",
    )

    # The Ollama client receives the router-selected model
    assert calls["model"] == routing["ollama_model"]

    # Analysis carries ML fields
    analysis = payload["analysis"]

    assert analysis["complexity_method"] == "ml"

    assert analysis["complexity_label"] in (
        "LOW",
        "MEDIUM",
        "HIGH",
    )

    # History records the actual Ollama model
    history = get_recent_requests(1)

    assert history

    latest = history[0]

    assert (
        latest["ollama_model"]
        == routing["ollama_model"]
    )

    assert (
        latest["selected_tier"]
        == routing["selected_tier"]
    )


def test_cache_hit_reports_original_ollama_model(
    client,
    monkeypatch,
):
    prompt = "Cached prompt with real model"

    save_cached_response(
        prompt,
        "cached response",
        "llama3.2:3b",
        5,
        0.0005,
    )

    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None:
            (_ for _ in ()).throw(
                AssertionError(
                    "Ollama called"
                )
            ),
    )

    response = client.post(
        "/api/optimize",
        json={
            "prompt": prompt,
        },
    )

    payload = response.get_json()

    assert payload["success"] is True

    assert payload["cache"]["hit"] is True

    assert (
        payload["cache"]["cached_model"]
        == "llama3.2:3b"
    )

    assert (
        payload["cache"]["cached_tier"]
        == "MEDIUM"
    )

    assert payload["response"] == "cached response"