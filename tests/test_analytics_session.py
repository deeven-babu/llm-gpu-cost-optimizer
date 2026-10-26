"""
Analytics session (Phase 11) tests.

Covers:
- Manager-only access to the new-session endpoint (employee/anonymous denied)
- Session reset excludes pre-session requests from Overview analytics
- New requests after the reset appear in Overview analytics
- Historical rows (requests) are never deleted
- The History API keeps serving all requests regardless of the session
"""
import sqlite3
import time

import utils.database as database


def _request_count():
    connection = sqlite3.connect(database.DATABASE_PATH)
    count = connection.execute(
        "SELECT COUNT(*) FROM request_history"
    ).fetchone()[0]
    connection.close()
    return count


def _insert_request(
    username,
    created_at=None,
    prompt="Session test prompt",
):
    """
    Insert a request_history row, optionally with an explicit
    deterministic timestamp (defaults to the current UTC time).
    """
    if created_at is None:
        created_at = database.utc_timestamp()

    connection = sqlite3.connect(database.DATABASE_PATH)

    connection.execute(
        """
        INSERT INTO request_history
        (
            prompt, response, task_type, token_estimate,
            input_tokens, output_tokens, complexity, required_quality,
            selected_model, cache_hit, optimized_cost, baseline_cost,
            savings, username, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            prompt, "response", "code_generation", 10,
            8, 2, 30, 70,
            "small", 0, 0.001, 0.01,
            0.009, username, created_at,
        ),
    )

    connection.commit()
    connection.close()


# =============================================================
# ENDPOINT ACCESS CONTROL
# =============================================================

def test_manager_can_start_new_session(client):

    response = client.post("/api/analytics/new-session")

    assert response.status_code == 200

    payload = response.get_json()

    assert payload["success"] is True

    assert payload["analytics_session_start"]

    # The session start must be visible to the dashboard API.
    dashboard = client.get("/api/dashboard").get_json()

    assert dashboard["analytics_session_start"]


def test_employee_cannot_start_new_session(employee_client):

    response = employee_client.post(
        "/api/analytics/new-session",
        follow_redirects=False,
    )

    assert response.status_code == 403


def test_anonymous_cannot_start_new_session(anonymous_client):

    response = anonymous_client.post(
        "/api/analytics/new-session",
        follow_redirects=False,
    )

    assert response.status_code == 401


# =============================================================
# DATABASE SAFETY
# =============================================================

def test_new_session_does_not_delete_records(client):

    _insert_request(
        "manager",
        "2026-01-01 00:00:00",
        prompt="Before session",
    )

    assert _request_count() == 1

    response = client.post("/api/analytics/new-session")

    assert response.status_code == 200

    # The row must still exist, completely untouched.
    assert _request_count() == 1

    connection = sqlite3.connect(database.DATABASE_PATH)

    prompt = connection.execute(
        "SELECT prompt FROM request_history"
    ).fetchone()[0]

    connection.close()

    assert prompt == "Before session"


# =============================================================
# SESSION-SCOPED OVERVIEW ANALYTICS
# =============================================================

def test_dashboard_excludes_pre_session_requests(client):

    _insert_request(
        "manager",
        "2026-01-01 00:00:00",
    )

    with client.session_transaction() as flask_session:
        flask_session["analytics_session_start"] = (
            "2026-06-01 00:00:00"
        )

    payload = client.get("/api/dashboard").get_json()

    assert payload["total_requests"] == 0

    assert payload["recent_requests"] == []

    assert payload["requests_by_user"] == []

    assert payload["cache_hit_rate"] == 0.0

    assert payload["total_optimized_cost"] == 0

    assert payload["model_distribution"]["small_count"] == 0


def test_dashboard_includes_post_session_requests(client):

    _insert_request(
        "manager",
        "2026-01-01 00:00:00",
    )

    _insert_request(
        "manager",
        "2026-07-01 00:00:00",
        prompt="After session start",
    )

    with client.session_transaction() as flask_session:
        flask_session["analytics_session_start"] = (
            "2026-06-01 00:00:00"
        )

    payload = client.get("/api/dashboard").get_json()

    assert payload["total_requests"] == 1

    assert payload["recent_requests"][0]["prompt"] == (
        "After session start"
    )


def test_history_keeps_all_requests_regardless_of_session(client):

    _insert_request(
        "manager",
        "2026-01-01 00:00:00",
        prompt="Historical prompt",
    )

    _insert_request(
        "manager",
        "2026-07-01 00:00:00",
        prompt="Current prompt",
    )

    with client.session_transaction() as flask_session:
        flask_session["analytics_session_start"] = (
            "2026-06-01 00:00:00"
        )

    history = client.get("/api/history?limit=100").get_json()

    prompts = {
        row["prompt"]
        for row in history["requests"]
    }

    assert {"Historical prompt", "Current prompt"} <= prompts

    assert _request_count() == 2


# =============================================================
# END-TO-END RESET FLOW
# =============================================================

def test_endpoint_reset_excludes_previous_and_keeps_history(client):

    _insert_request(
        "manager",
        prompt="Pre-reset request",
    )

    # Ensure the request timestamp lands strictly before the
    # session-start timestamp (CURRENT_TIMESTAMP is second-granular).
    time.sleep(1.1)

    response = client.post("/api/analytics/new-session")

    assert response.status_code == 200

    payload = client.get("/api/dashboard").get_json()

    assert payload["total_requests"] == 0

    # A request made after the reset appears in the session analytics.
    _insert_request(
        "manager",
        prompt="Post-reset request",
    )

    payload = client.get("/api/dashboard").get_json()

    assert payload["total_requests"] == 1

    assert payload["recent_requests"][0]["prompt"] == (
        "Post-reset request"
    )

    # Both rows remain stored; history is complete.
    assert _request_count() == 2

    history = client.get("/api/history?limit=100").get_json()

    prompts = {
        row["prompt"]
        for row in history["requests"]
    }

    assert "Pre-reset request" in prompts
