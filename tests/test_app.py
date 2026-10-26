import app as app_module

from utils.analyzer import (
    analyze_prompt,
    calculate_required_capability,
)

from utils.cache import (
    get_cached_response,
    save_cached_response,
)

from utils.cost import (
    calculate_baseline_cost,
    calculate_cost,
    calculate_cost_breakdown,
    calculate_savings,
)

from utils.models import (
    get_all_models,
)

from utils.router import (
    select_model,
)


def test_flask_app_starts():

    assert app_module.app.name == "app"

    assert app_module.app.url_map


def test_pages_return_success(client):

    for path in (
        "/dashboard",
        "/playground",
        "/simulator",
        "/models",
        "/history",
    ):

        response = client.get(
            path
        )

        assert (
            response.status_code
            == 200
        )


def test_api_routes_return_success(client):

    assert (
        client.get(
            "/api/dashboard"
        ).status_code
        == 200
    )

    assert (
        client.get(
            "/api/history"
        ).status_code
        == 200
    )

    response = client.post(
        "/api/simulate",
        json={
            "requests": 100,
            "cache_hit_rate": 25,
            "required_quality": 80,
            "input_tokens": 500,
            "output_tokens": 700,
            "complexity": 50,
            "task_type": "simple",
        },
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        response.get_json()[
            "success"
        ]
        is True
    )


def test_analyzer_returns_phase4_token_fields():

    result = analyze_prompt(
        "Explain why this API design is a tradeoff."
    )

    assert (
        "input_token_estimate"
        in result
    )

    assert (
        "output_token_estimate"
        in result
    )

    assert (
        "token_estimate"
        in result
    )

    assert (
        result[
            "input_token_estimate"
        ]
        >= 1
    )

    assert (
        result[
            "output_token_estimate"
        ]
        >= 1
    )

    assert (
        result[
            "token_estimate"
        ]
        ==
        result[
            "input_token_estimate"
        ]
        +
        result[
            "output_token_estimate"
        ]
    )


def test_analyzer_detects_expected_task_types():

    assert (
        analyze_prompt(
            "Hello"
        )["task_type"]
        == "simple"
    )

    assert (
        analyze_prompt(
            "Summarize this report"
        )["task_type"]
        == "summarization"
    )

    assert (
        analyze_prompt(
            "Write Python code for an API"
        )["task_type"]
        == "coding"
    )

    assert (
        analyze_prompt(
            "Why should we compare these options?"
        )["task_type"]
        == "reasoning"
    )


def test_analyzer_detects_complexity_levels():

    assert (
        analyze_prompt(
            "Hello"
        )["complexity"]
        == "LOW"
    )

    medium = analyze_prompt(
        "Why should we compare these designs step by step?"
    )

    assert (
        medium["complexity"]
        == "MEDIUM"
    )

    high = analyze_prompt(
        "Design and implement a Python API architecture. "
        "First compare algorithms, then explain complexity "
        "and performance. It must handle edge cases, "
        "constraints, compatibility, testing, and tradeoffs."
    )

    assert (
        high["complexity"]
        == "HIGH"
    )


def test_capability_is_bounded():

    for complexity in range(
        0,
        101,
        10,
    ):

        value = (
            calculate_required_capability(
                complexity,
                70,
                "simple",
            )
        )

        assert (
            0
            <= value
            <= 100
        )


def test_capability_is_monotonic():

    complexity_values = [
        calculate_required_capability(
            value,
            70,
            "simple",
        )

        for value in (
            10,
            50,
            90,
        )
    ]

    quality_values = [
        calculate_required_capability(
            50,
            value,
            "simple",
        )

        for value in (
            30,
            65,
            95,
        )
    ]

    assert (
        complexity_values
        == sorted(
            complexity_values
        )
    )

    assert (
        quality_values
        == sorted(
            quality_values
        )
    )


def test_router_uses_capability_boundaries():

    expected = {

        20: "small",

        40: "small",

        41: "medium",

        65: "medium",

        70: "medium",

        71: "large",

        95: "large",
    }

    for (
        required_capability,
        model_name,
    ) in expected.items():

        result = select_model(
            required_capability
        )

        assert (
            result["selected_model"]
            == model_name
        )

        assert (
            result[
                "model_capability"
            ]
            >= required_capability
        )


def test_router_supports_all_capabilities():

    for required_capability in range(
        96
    ):

        result = select_model(
            required_capability
        )

        assert (
            result[
                "model_capability"
            ]
            >= required_capability
        )


def test_router_does_not_recalculate_capability():

    result = select_model({

        "required_capability": 41,

        "required_quality": 0,

        "complexity_score": 100,

        "task_type": "simple",
    })

    assert (
        result[
            "selected_model"
        ]
        == "medium"
    )

    assert (
        result[
            "required_capability"
        ]
        == 41
    )


def test_router_above_maximum():

    result = select_model(
        96
    )

    assert (
        result[
            "selected_model"
        ]
        == "large"
    )

    assert (
        result[
            "model_capability"
        ]
        == 95
    )

    assert (
        result[
            "capability_satisfied"
        ]
        is False
    )


# =============================================================
# PHASE 4 COST TESTS
# =============================================================

def test_cost_breakdown_contains_all_components():

    result = calculate_cost_breakdown(
        "medium",
        500,
        1000,
    )

    assert (
        result[
            "input_tokens"
        ]
        == 500
    )

    assert (
        result[
            "output_tokens"
        ]
        == 1000
    )

    assert (
        result[
            "total_tokens"
        ]
        == 1500
    )

    assert (
        result[
            "input_cost"
        ]
        > 0
    )

    assert (
        result[
            "output_cost"
        ]
        > 0
    )

    assert (
        result[
            "token_cost"
        ]
        > 0
    )

    assert (
        result[
            "gpu_cost"
        ]
        > 0
    )

    assert (
        result[
            "infrastructure_cost"
        ]
        > 0
    )

    assert (
        result[
            "runtime_seconds"
        ]
        > 0
    )

    assert (
        result[
            "total_cost"
        ]
        > 0
    )


def test_total_cost_is_sum_of_components():

    result = calculate_cost_breakdown(
        "large",
        1000,
        2000,
    )

    expected = round(
        result["token_cost"]
        + result["gpu_cost"]
        + result[
            "infrastructure_cost"
        ],
        6,
    )

    assert (
        result["total_cost"]
        == expected
    )


def test_output_tokens_affect_cost():

    small_output = (
        calculate_cost_breakdown(
            "medium",
            1000,
            500,
        )
    )

    large_output = (
        calculate_cost_breakdown(
            "medium",
            1000,
            2000,
        )
    )

    assert (
        large_output["total_cost"]
        >
        small_output["total_cost"]
    )


def test_large_model_costs_more_than_small():

    small = (
        calculate_cost_breakdown(
            "small",
            1000,
            1000,
        )
    )

    large = (
        calculate_cost_breakdown(
            "large",
            1000,
            1000,
        )
    )

    assert (
        large["total_cost"]
        >
        small["total_cost"]
    )


def test_baseline_uses_large():

    baseline = (
        calculate_baseline_cost(
            500,
            1000,
        )
    )

    large = (
        calculate_cost_breakdown(
            "large",
            500,
            1000,
        )["total_cost"]
    )

    assert (
        baseline
        == large
    )


def test_savings_calculation():

    savings = calculate_savings(
        10.0,
        4.0,
    )

    assert (
        savings["baseline"]
        == 10.0
    )

    assert (
        savings["optimized"]
        == 4.0
    )

    assert (
        savings["savings"]
        == 6.0
    )

    assert (
        savings[
            "savings_percentage"
        ]
        == 60.0
    )


# =============================================================
# OPTIMIZE TESTS
# =============================================================

def test_optimize_cache_miss(
    client,
    monkeypatch,
):

    calls = {}

    def fake_generate(prompt, model=None):
        calls["prompt"] = prompt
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
            "prompt":
                "Write a short summary",
            "required_quality":
                70,
        },
    )

    payload = (
        response.get_json()
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        payload["success"]
        is True
    )

    assert (
        payload[
            "cache"
        ]["hit"]
        is False
    )

    assert (
        payload["response"]
        == "mocked response"
    )

    assert (
        payload[
            "analysis"
        ][
            "input_token_estimate"
        ]
        >= 1
    )

    assert (
        payload[
            "analysis"
        ][
            "output_token_estimate"
        ]
        >= 1
    )

    assert (
        payload[
            "cost"
        ][
            "optimized_breakdown"
        ][
            "token_cost"
        ]
        >= 0
    )

    assert (
        payload[
            "cost"
        ][
            "optimized_breakdown"
        ][
            "gpu_cost"
        ]
        >= 0
    )

    # Ollama receives the router-selected real model
    assert (
        calls["prompt"]
        == "Write a short summary"
    )

    assert (
        calls["model"]
        == payload["routing"][
            "ollama_model"
        ]
    )

    assert (
        calls["model"]
        in (
            "llama3.2:1b",
            "llama3.2:3b",
            "deepseek-r1:7b",
        )
    )


def test_optimize_cache_hit_does_not_call_ollama(
    client,
    monkeypatch,
):

    prompt = (
        "Use this cached answer"
    )

    save_cached_response(
        prompt,
        "cached response",
        "small",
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
            "required_quality": 70,
        },
    )

    payload = (
        response.get_json()
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        payload[
            "cache"
        ]["hit"]
        is True
    )

    assert (
        payload["response"]
        == "cached response"
    )

    assert (
        get_cached_response(
            prompt
        )["response"]
        == "cached response"
    )


def test_optimize_cache_hit_reports_phase5_cache_info(
    client,
):

    prompt = "Use this cached answer"

    save_cached_response(
        prompt,
        "cached response",
        "small",
        5,
        0.0005,
    )

    response = client.post(
        "/api/optimize",
        json={
            "prompt": prompt,
            "required_quality": 70,
        },
    )

    payload = response.get_json()

    assert payload["cache"]["hit"] is True

    assert (
        payload["cache"]["source"]
        == "exact"
    )

    assert (
        payload["cache"][
            "similarity_score"
        ]
        == 1.0
    )

    assert (
        payload["cache"][
            "cached_model"
        ]
        == "small"
    )

    assert (
        payload["cache"][
            "created_at"
        ]
        is not None
    )

    assert (
        payload["cache"][
            "cache_savings"
        ]
        > 0
    )

    assert (
        payload["cost"][
            "optimized_breakdown"
        ]["total_cost"]
        == 0.0
    )


def test_optimize_similar_hit_does_not_call_ollama(
    client,
    monkeypatch,
):

    prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights"
    )

    similar_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights please"
    )

    save_cached_response(
        prompt,
        "cached summary",
        "medium",
        60,
        0.002,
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
            "prompt": similar_prompt,
            "required_quality": 70,
        },
    )

    payload = response.get_json()

    assert payload["success"] is True

    assert payload["cache"]["hit"] is True

    assert (
        payload["cache"]["source"]
        == "similar"
    )

    assert (
        payload["cache"][
            "similarity_score"
        ]
        >= 0.90
    )

    assert (
        payload["cache"][
            "cached_model"
        ]
        == "medium"
    )

    assert (
        payload["response"]
        == "cached summary"
    )


def test_optimize_similar_hit_capability_guard(
    client,
    monkeypatch,
):

    prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights"
    )

    similar_prompt = (
        "Summarize the quarterly report and include "
        "the key financial highlights please"
    )

    save_cached_response(
        prompt,
        "cached summary",
        "small",
        60,
        0.002,
    )

    calls = {"count": 0}

    def fake_generate(prompt, model=None):
        calls["count"] += 1
        return "fresh response"

    monkeypatch.setattr(
        app_module,
        "generate_response",
        fake_generate,
    )

    response = client.post(
        "/api/optimize",
        json={
            "prompt": similar_prompt,
            "required_quality": 95,
        },
    )

    payload = response.get_json()

    assert payload["success"] is True

    assert payload["cache"]["hit"] is False

    assert calls["count"] == 1

    assert payload["response"] == "fresh response"


# =============================================================
# SIMULATOR TESTS
# =============================================================

def test_simulator_returns_phase4_breakdown(
    client,
):

    response = client.post(
        "/api/simulate",
        json={

            "requests":
                1000,

            "cache_hit_rate":
                30,

            "required_quality":
                80,

            "input_tokens":
                500,

            "output_tokens":
                1000,

            "complexity":
                50,

            "task_type":
                "simple",
        },
    )

    assert (
        response.status_code
        == 200
    )

    payload = (
        response.get_json()
    )

    assert (
        payload["success"]
        is True
    )

    breakdown = (
        payload[
            "cost"
        ][
            "optimized_breakdown"
        ]
    )

    assert (
        "token_cost"
        in breakdown
    )

    assert (
        "gpu_cost"
        in breakdown
    )

    assert (
        "infrastructure_cost"
        in breakdown
    )

    assert (
        "runtime_seconds"
        in breakdown
    )


def test_simulator_separates_input_and_output_tokens(
    client,
):

    response = client.post(
        "/api/simulate",
        json={

            "requests":
                100,

            "cache_hit_rate":
                0,

            "required_quality":
                80,

            "input_tokens":
                100,

            "output_tokens":
                3000,

            "complexity":
                50,

            "task_type":
                "reasoning",
        },
    )

    payload = (
        response.get_json()
    )

    assert (
        payload["inputs"][
            "input_tokens"
        ]
        == 100
    )

    assert (
        payload["inputs"][
            "output_tokens"
        ]
        == 3000
    )


def test_simulator_cache_reduces_cost(
    client,
):

    no_cache = client.post(
        "/api/simulate",
        json={

            "requests":
                1000,

            "cache_hit_rate":
                0,

            "required_quality":
                80,

            "input_tokens":
                500,

            "output_tokens":
                1000,

            "complexity":
                50,

            "task_type":
                "simple",
        },
    ).get_json()


    high_cache = client.post(
        "/api/simulate",
        json={

            "requests":
                1000,

            "cache_hit_rate":
                80,

            "required_quality":
                80,

            "input_tokens":
                500,

            "output_tokens":
                1000,

            "complexity":
                50,

            "task_type":
                "simple",
        },
    ).get_json()


    assert (
        high_cache[
            "cost"
        ]["optimized"]
        <
        no_cache[
            "cost"
        ]["optimized"]
    )