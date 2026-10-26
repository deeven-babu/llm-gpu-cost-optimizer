import logging
import math
import os
import sqlite3

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from utils.analyzer import (
    analyze_prompt,
    calculate_required_capability,
)

from utils.auth import (
    authenticate,
    get_current_user,
    role_required,
)

from utils.cache import (
    get_cached_response,
    get_cache_statistics,
    save_cached_response,
)

from utils.cost import (
    calculate_cost_breakdown,
    calculate_savings,
)

from utils.cost_waste import (
    analyze_cost_waste,
    get_cost_waste_statistics,
    STATUS_RIGHT_SIZED,
    STATUS_POTENTIAL_WASTE,
    STATUS_CACHE_OPTIMIZED,
    STATUS_ROUTING_INCONSISTENCY,
    STATUS_UNKNOWN,
)

from utils.database import (
    get_dashboard_statistics,
    get_recent_requests,
    initialize_database,
    save_request,
    utc_timestamp,
)

from utils.models import (
    get_all_models,
    get_model_catalog,
    get_model_name_for_ollama_model,
    get_ollama_model_for_model,
    get_tier_for_model,
)

from utils.ollama_client import (
    generate_response,
)

from utils.router import select_model


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(message)s",
)


app = Flask(__name__)

# Demo session signing key. Override with the
# LLMGPU_SECRET_KEY environment variable for real use.
app.secret_key = os.environ.get(
    "LLMGPU_SECRET_KEY",
    "llmgpu-hackathon-demo-secret",
)


@app.context_processor
def inject_current_user():
    """
    Expose the authenticated user (or None) to every template so the
    navigation bar and header can be role-aware without each route
    passing the user explicitly.
    """
    return {"current_user": get_current_user()}


# =============================================================
# AUTHENTICATION
# =============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    user = get_current_user()

    if user is not None:

        return redirect(
            url_for(
                "dashboard"
                if user["role"] == "manager"
                else "playground"
            )
        )

    error = None

    if request.method == "POST":

        username = request.form.get(
            "username"
        )

        password = request.form.get(
            "password"
        )

        user = authenticate(
            username,
            password,
        )

        if user is None:

            error = (
                "Invalid username or password. "
                "Use one of the demo accounts."
            )

        else:

            session["user"] = user

            return redirect(
                url_for(
                    "dashboard"
                    if user["role"] == "manager"
                    else "playground"
                )
            )

    return render_template(
        "login.html",
        active=None,
        error=error,
    )


@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("login")
    )


def _tier_for_cached_model(model_reference):
    """
    Resolve the routing tier for a cached model reference,
    which may be a legacy tier name ("small") or a real
    Ollama model name ("llama3.2:1b").
    """
    registry_name = (
        get_model_name_for_ollama_model(
            model_reference
        )
        or model_reference
    )

    try:

        return get_tier_for_model(
            registry_name
        )

    except ValueError:

        return None


def dashboard_data():

    statistics = (
        get_dashboard_statistics()
    )

    recent_requests = (
        get_recent_requests(100)
    )

    model_counts = (
        statistics[
            "model_distribution"
        ]
    )

    return {
        **statistics,

        "recent_requests":
            recent_requests,

        "summary": {
            "total_requests":
                statistics[
                    "total_requests"
                ],

            "cache_hits":
                statistics[
                    "cache_hits"
                ],

            "optimized_cost":
                statistics[
                    "total_optimized_cost"
                ],

            "baseline_cost":
                statistics[
                    "total_baseline_cost"
                ],

            "savings":
                statistics[
                    "total_savings"
                ],

            "cache_hit_rate":
                statistics[
                    "cache_hit_rate"
                ],

            "savings_percentage":
                statistics[
                    "savings_percentage"
                ],
        },

        "models": [
            {
                "model":
                    name.title(),

                "count":
                    model_counts[
                        f"{name}_count"
                    ],

                "ollama_model":
                    get_ollama_model_for_model(
                        name
                    ),
            }

            for name in (
                "small",
                "medium",
                "large",
            )

            if model_counts[
                f"{name}_count"
            ]
        ],

        "trend": [
            {
                "id":
                    row["id"],

                "optimized_cost":
                    row[
                        "optimized_cost"
                    ],

                "baseline_cost":
                    row[
                        "baseline_cost"
                    ],

                "savings":
                    row["savings"],
            }

            for row in reversed(
                recent_requests
            )
        ],
    }


@app.route("/")
def index():

    """
    Public landing page (Phase 10.2).

    Anonymous visitors see the start page; authenticated users are
    forwarded straight to their role-based destination. Authentication
    logic itself is unchanged.
    """

    user = get_current_user()

    if user is not None:

        return redirect(
            url_for(
                "dashboard"
                if user["role"] == "manager"
                else "playground"
            )
        )

    return render_template("landing.html")


@app.route("/dashboard")
@role_required("manager")
def dashboard():

    return render_template(
        "dashboard.html",
        data=dashboard_data(),
        active="dashboard",
    )


@app.route("/playground")
@role_required("manager", "employee")
def playground():

    return render_template(
        "playground.html",
        active="playground",
    )


@app.route("/simulator")
@role_required("manager")
def simulator():

    return render_template(
        "simulator.html",
        active="simulator",
    )


@app.route("/models")
@role_required("manager")
def models():

    return render_template(
        "models.html",
        active="models",
        models=get_all_models(),
    )


@app.route("/history")
@role_required("manager")
def history():

    return render_template(
        "history.html",
        active="history",
        requests=get_recent_requests(100),
    )


# =============================================================
# OPTIMIZE
# =============================================================

@app.post("/api/optimize")
@role_required("manager", "employee")
def optimize():

    payload = request.get_json(
        silent=True
    )

    if payload is None:

        payload = (
            request.form.to_dict()
            if request.form
            else {}
        )

    prompt = str(
        payload.get("prompt")
        or ""
    ).strip()

    if not prompt:

        return jsonify({
            "success": False,
            "error":
                "Enter a prompt to optimize.",
        }), 400

    requested_quality = (
        payload.get(
            "required_quality"
        )
    )

    if requested_quality not in (
        None,
        "",
    ):

        try:

            requested_quality = int(
                requested_quality
            )

        except (
            TypeError,
            ValueError,
        ):

            return jsonify({
                "success": False,
                "error":
                    "Required quality must be "
                    "a number from 0 to 100.",
            }), 400

        requested_quality = max(
            0,
            min(
                100,
                requested_quality,
            ),
        )

    try:

        # -----------------------------------------------------
        # 1. Analyze
        # -----------------------------------------------------

        analysis = analyze_prompt(
            prompt,
            requested_quality,
        )

        # -----------------------------------------------------
        # 2. Route
        # -----------------------------------------------------

        routing = select_model(
            analysis
        )

        # -----------------------------------------------------
        # 3. Cache
        # -----------------------------------------------------

        cached = get_cached_response(
            prompt,
            analysis[
                "required_capability"
            ],
        )

        cache_hit = (
            cached is not None
        )

        # -----------------------------------------------------
        # 4. Generate / calculate optimized cost
        # -----------------------------------------------------

        cache_savings = 0.0

        if cache_hit:

            response_text = cached[
                "response"
            ]

            optimized_breakdown = {
                "input_tokens":
                    analysis[
                        "input_token_estimate"
                    ],

                "output_tokens":
                    analysis[
                        "output_token_estimate"
                    ],

                "total_tokens":
                    analysis[
                        "token_estimate"
                    ],

                "input_cost": 0.0,
                "output_cost": 0.0,
                "token_cost": 0.0,
                "runtime_seconds": 0.0,
                "gpu_cost": 0.0,
                "infrastructure_cost": 0.0,
                "total_cost": 0.0,
            }

            cache_savings = (
                calculate_cost_breakdown(
                    routing["model"],
                    analysis[
                        "input_token_estimate"
                    ],
                    analysis[
                        "output_token_estimate"
                    ],
                )[
                    "total_cost"
                ]
            )

        else:

            response_text = (
                generate_response(
                    prompt,
                    model=routing[
                        "ollama_model"
                    ],
                )
            )

            optimized_breakdown = (
                calculate_cost_breakdown(
                    routing["model"],
                    analysis[
                        "input_token_estimate"
                    ],
                    analysis[
                        "output_token_estimate"
                    ],
                )
            )

            save_cached_response(
                prompt,
                response_text,
                routing["ollama_model"],
                analysis[
                    "token_estimate"
                ],
                optimized_breakdown[
                    "total_cost"
                ],
            )

        # -----------------------------------------------------
        # 5. Baseline
        # -----------------------------------------------------

        baseline_breakdown = (
            calculate_cost_breakdown(
                "large",
                analysis[
                    "input_token_estimate"
                ],
                analysis[
                    "output_token_estimate"
                ],
            )
        )

        # -----------------------------------------------------
        # 6. Savings
        # -----------------------------------------------------

        costs = calculate_savings(
            baseline_breakdown[
                "total_cost"
            ],
            optimized_breakdown[
                "total_cost"
            ],
        )

        # -----------------------------------------------------
        # 7. Database
        # -----------------------------------------------------

        save_request(
            prompt,
            analysis[
                "task_type"
            ],
            analysis[
                "token_estimate"
            ],
            analysis[
                "complexity_score"
            ],
            analysis[
                "required_quality"
            ],
            routing["model"],
            cache_hit,
            costs["optimized"],
            costs["baseline"],
            costs["savings"],
            response_text,
            analysis[
                "input_token_estimate"
            ],
            analysis[
                "output_token_estimate"
            ],
            optimized_breakdown,
            ollama_model=routing[
                "ollama_model"
            ],
            selected_tier=routing[
                "selected_tier"
            ],
            username=(
                get_current_user()
                or {}
            ).get("username"),
        )

        # -----------------------------------------------------
        # 8. Response
        # -----------------------------------------------------

        return jsonify({
            "success": True,

            "response":
                response_text,

            "analysis":
                analysis,

            "routing":
                routing,

            "cache": {
                "hit":
                    cache_hit,

                "source":
                    cached["source"]
                    if cache_hit
                    else None,

                "similarity_score":
                    cached[
                        "similarity_score"
                    ]
                    if cache_hit
                    else None,

                "cached_model":
                    cached["model"]
                    if cache_hit
                    else None,

                "cached_tier":
                    _tier_for_cached_model(
                        cached["model"]
                    )
                    if cache_hit
                    else None,

                "created_at":
                    cached["created_at"]
                    if cache_hit
                    else None,

                "hit_count":
                    cached["hit_count"]
                    if cache_hit
                    else None,

                "cache_savings":
                    round(
                        cache_savings,
                        6,
                    ),
            },

            "cost": {
                **costs,

                "optimized_breakdown":
                    optimized_breakdown,

                "baseline_breakdown":
                    baseline_breakdown,
            },
        })

    except (
        RuntimeError,
        sqlite3.Error,
        OSError,
        ValueError,
    ) as error:

        logging.exception(
            "Optimization request failed"
        )

        return jsonify({
            "success": False,
            "error":
                str(error)
                or
                "The optimization request failed.",
        }), 503


def _build_simulation_cost_waste(
    routing,
    required_capability,
    cache_hit_rate,
    input_tokens,
    output_tokens,
):
    """
    Build cost waste analysis for the What-If Simulator.

    Reuses existing router/model capability definitions.
    """
    # If cache hit rate is 100%, no model inference needed
    if cache_hit_rate >= 100:
        return {
            "optimization_status": STATUS_CACHE_OPTIMIZED,
            "required_capability": required_capability,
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

    selected_model = routing.get("model")
    selected_tier = routing.get("selected_tier")
    selected_capability = routing.get("capability")

    # Check for routing inconsistency: selected model cannot handle requirement
    if selected_capability is not None and required_capability is not None:
        if selected_capability < required_capability:
            return {
                "optimization_status": STATUS_ROUTING_INCONSISTENCY,
                "required_capability": required_capability,
                "selected_capability": selected_capability,
                "selected_model": selected_model,
                "selected_tier": selected_tier,
                "recommended_model": None,
                "recommended_tier": None,
                "recommended_ollama_model": None,
                "selected_cost": None,
                "recommended_cost": None,
                "potential_saving": None,
                "potential_saving_percent": None,
            }

    # Get the cheapest capable model (reuses existing router)
    from utils.cost_waste import _get_cheapest_capable_model

    recommended = _get_cheapest_capable_model(
        required_capability
    )
    if recommended is None:
        return {
            "optimization_status": STATUS_UNKNOWN,
            "required_capability": required_capability,
            "selected_capability": selected_capability,
            "selected_model": selected_model,
            "selected_tier": selected_tier,
        }

    # Calculate costs using existing cost calculation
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
    if selected_model and selected_model.lower() == recommended[
        "model"
    ].lower():
        optimization_status = STATUS_RIGHT_SIZED
        potential_saving = 0.0
        potential_saving_percent = 0.0
    elif (
        selected_cost is not None
        and recommended_cost is not None
        and selected_cost > 0
    ):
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


# =============================================================
# WHAT-IF SIMULATOR
# =============================================================

@app.post("/api/simulate")
@role_required("manager")
def simulate():

    payload = request.get_json(
        silent=True
    )

    if not isinstance(
        payload,
        dict,
    ):

        return jsonify({
            "success": False,
            "error":
                "Simulation input must "
                "be a JSON object.",
        }), 400

    def number(
        name,
        minimum,
        maximum,
        integer=True,
    ):

        value = payload.get(
            name
        )

        try:

            parsed = (
                int(value)
                if integer
                else float(value)
            )

        except (
            TypeError,
            ValueError,
        ):

            raise ValueError(
                f"{name} must be numeric."
            )

        if not math.isfinite(
            parsed
        ):

            raise ValueError(
                f"{name} must be finite."
            )

        if (
            parsed < minimum
            or parsed > maximum
        ):

            raise ValueError(
                f"{name} must be between "
                f"{minimum} and {maximum}."
            )

        return parsed

    try:

        # -----------------------------------------------------
        # Workload
        # -----------------------------------------------------

        total_requests = number(
            "requests",
            0,
            1_000_000,
        )

        cache_hit_rate = number(
            "cache_hit_rate",
            0,
            100,
            integer=False,
        )

        required_quality = number(
            "required_quality",
            0,
            100,
        )

        # Phase 4:
        # Separate input and output tokens
        input_tokens = number(
            "input_tokens",
            0,
            5000,
        )

        output_tokens = number(
            "output_tokens",
            0,
            10000,
        )

        complexity_score = number(
            "complexity",
            0,
            100,
        )

        task_type = str(
            payload.get(
                "task_type"
            )
            or "simple"
        ).strip().lower()

        allowed_task_types = {
            "simple",
            "summarization",
            "creative",
            "coding",
            "reasoning",
        }

        if task_type not in (
            allowed_task_types
        ):

            raise ValueError(
                "Invalid task type."
            )

        # -----------------------------------------------------
        # Capability
        # -----------------------------------------------------

        required_capability = (
            calculate_required_capability(
                complexity_score,
                required_quality,
                task_type,
            )
        )

        # -----------------------------------------------------
        # Smart routing
        # -----------------------------------------------------

        routing = select_model(
            required_capability
        )

        # -----------------------------------------------------
        # Cache
        # -----------------------------------------------------

        cache_hits = (
            total_requests
            * cache_hit_rate
            / 100
        )

        cache_misses = (
            total_requests
            - cache_hits
        )

        # -----------------------------------------------------
        # Baseline
        # -----------------------------------------------------

        baseline_breakdown = (
            calculate_cost_breakdown(
                "large",
                input_tokens,
                output_tokens,
            )
        )

        # -----------------------------------------------------
        # Optimized
        # -----------------------------------------------------

        optimized_breakdown = (
            calculate_cost_breakdown(
                routing["model"],
                input_tokens,
                output_tokens,
            )
        )

        # -----------------------------------------------------
        # Total scenario cost
        # -----------------------------------------------------

        baseline_total = (
            total_requests
            * baseline_breakdown[
                "total_cost"
            ]
        )

        optimized_total = (
            cache_misses
            * optimized_breakdown[
                "total_cost"
            ]
        )

        costs = calculate_savings(
            baseline_total,
            optimized_total,
        )

        # -----------------------------------------------------
        # Savings breakdown
        # -----------------------------------------------------

        cache_savings = max(
            0.0,
            cache_hits
            * baseline_breakdown[
                "total_cost"
            ],
        )

        routing_savings = max(
            0.0,
            cache_misses
            * (
                baseline_breakdown[
                    "total_cost"
                ]
                -
                optimized_breakdown[
                    "total_cost"
                ]
            ),
        )

        # -----------------------------------------------------
        # Model distribution
        # -----------------------------------------------------

        model_distribution = {

            "Small":
                round(
                    cache_misses
                    if routing[
                        "model"
                    ] == "small"
                    else 0,
                    2,
                ),

            "Medium":
                round(
                    cache_misses
                    if routing[
                        "model"
                    ] == "medium"
                    else 0,
                    2,
                ),

            "Large":
                round(
                    cache_misses
                    if routing[
                        "model"
                    ] == "large"
                    else 0,
                    2,
                ),
        }

        model_details = (
            get_all_models()[
                routing["model"]
            ]
        )

        return jsonify({

            "success": True,

            "inputs": {

                "requests":
                    total_requests,

                "cache_hit_rate":
                    cache_hit_rate,

                "required_quality":
                    required_quality,

                "input_tokens":
                    input_tokens,

                "output_tokens":
                    output_tokens,

                "complexity":
                    complexity_score,

                "task_type":
                    task_type,
            },

            "capability": {

                "required":
                    required_capability,

                "complexity":
                    complexity_score,

                "quality":
                    required_quality,

                "task_type":
                    task_type,
            },

            "routing": {

                "selected_model":
                    routing[
                        "model"
                    ],

                "selected_tier":
                    routing[
                        "selected_tier"
                    ],

                "ollama_model":
                    routing[
                        "ollama_model"
                    ],

                "execution_node":
                    routing[
                        "execution_node"
                    ],

                "quality":
                    routing[
                        "quality"
                    ],

                "capability":
                    routing[
                        "capability"
                    ],

                "required_capability":
                    routing[
                        "required_capability"
                    ],

                "input_cost_per_1k":
                    model_details[
                        "input_cost_per_1k"
                    ],

                "output_cost_per_1k":
                    model_details[
                        "output_cost_per_1k"
                    ],

                "capability_satisfied":
                    routing[
                        "capability_satisfied"
                    ],

                "reason":
                    routing[
                        "reason"
                    ],
            },

            "cache": {

                "hits":
                    round(
                        cache_hits,
                        2,
                    ),

                "misses":
                    round(
                        cache_misses,
                        2,
                    ),

                "hit_rate":
                    cache_hit_rate,
            },

            "cost": {

                "baseline":
                    costs[
                        "baseline"
                    ],

                "optimized":
                    costs[
                        "optimized"
                    ],

                "savings":
                    costs[
                        "savings"
                    ],

                "savings_percentage":
                    costs[
                        "savings_percentage"
                    ],

                "cache_savings":
                    round(
                        cache_savings,
                        6,
                    ),

                "routing_savings":
                    round(
                        routing_savings,
                        6,
                    ),

                "baseline_breakdown":
                    baseline_breakdown,

                "optimized_breakdown":
                    optimized_breakdown,
            },

            "model_distribution":
                model_distribution,

            "model_catalog":
                get_model_catalog(),

            "cost_waste":
                _build_simulation_cost_waste(
                    routing,
                    required_capability,
                    cache_hit_rate,
                    input_tokens,
                    output_tokens,
                ),
        })

    except ValueError as error:

        return jsonify({
            "success": False,
            "error": str(error),
        }), 400


# =============================================================
# DASHBOARD API
# =============================================================

@app.post("/api/analytics/new-session")
@role_required("manager")
def new_analytics_session():

    """
    Start a fresh Manager analytics session (Phase 11).

    Stores a session-start timestamp in the Manager's Flask session so
    Overview metrics only aggregate requests recorded from this point
    on. No database rows are modified, added, or deleted; cache, users,
    model configuration, and authentication are untouched.
    """

    started_at = utc_timestamp()

    session["analytics_session_start"] = started_at

    return jsonify({
        "success": True,

        "analytics_session_start":
            started_at,

        "message":
            "New analytics session started.",
    })


@app.get("/api/dashboard")
@role_required("manager")
def dashboard_api():

    try:

        session_start = session.get(
            "analytics_session_start"
        )

        recent_requests = get_recent_requests(
            50,
            since=session_start,
        )

        return jsonify({
            **get_dashboard_statistics(
                since=session_start,
            ),

            **get_cache_statistics(),

            "recent_requests":
                recent_requests,

            "analytics_session_start":
                session_start,

            "model_catalog":
                get_model_catalog(),

            "cost_waste":
                get_cost_waste_statistics(
                    recent_requests
                ),
        })

    except sqlite3.Error as error:

        logging.exception(
            "Dashboard statistics failed"
        )

        return jsonify({
            "success": False,
            "error":
                f"Could not load dashboard "
                f"statistics: {error}",
        }), 503


# =============================================================
# HISTORY API
# =============================================================

@app.get("/api/history")
@role_required("manager")
def history_api():

    try:

        limit = request.args.get(
            "limit",
            50,
            type=int,
        )

        requests_list = get_recent_requests(
            max(
                1,
                min(
                    limit,
                    200,
                ),
            )
        )

        # Add optimization status to each request
        for req in requests_list:
            waste_analysis = analyze_cost_waste(req)
            req["optimization_status"] = waste_analysis[
                "optimization_status"
            ]
            req["optimization_analysis"] = (
                waste_analysis
                if waste_analysis["optimization_status"]
                == STATUS_POTENTIAL_WASTE
                else None
            )

        return jsonify({
            "success": True,

            "requests":
                requests_list,
        })

    except (
        TypeError,
        sqlite3.Error,
    ) as error:

        logging.exception(
            "Request history failed"
        )

        return jsonify({
            "success": False,
            "error":
                f"Could not load request "
                f"history: {error}",
        }), 503


# =============================================================
# DATABASE
# =============================================================

initialize_database()


if __name__ == "__main__":

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000,
    )