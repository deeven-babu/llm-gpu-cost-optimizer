"""
Manager company-wide analytics and request tracking tests.

Covers:
- authenticated username/role association on optimize
- dashboard statistics aggregation (cost, savings, averages)
- requests-by-user breakdown
- manager history with user + role information
- empty database (no divide-by-zero / NaN)
- legacy records with missing username -> "Unknown / Legacy"
- employee cannot access manager analytics
"""
import sqlite3

import pytest

import app as app_module

import utils.database as database
from utils.database import (
    _resolve_role,
    _enrich_row,
    get_dashboard_statistics,
    get_recent_requests,
    save_request,
)


# =============================================================
# USERNAME / ROLE ASSOCIATION
# =============================================================

def test_resolve_role_manager():
    assert _resolve_role("manager") == "manager"


def test_resolve_role_employee():
    assert _resolve_role("employee") == "employee"


def test_resolve_role_none_is_legacy():
    assert _resolve_role(None) == "Legacy"


def test_resolve_role_unknown_is_legacy():
    assert _resolve_role("nobody") == "Legacy"


def test_enrich_row_adds_role():
    row = {"username": "manager", "id": 1}
    enriched = _enrich_row(row)
    assert enriched["role"] == "manager"
    assert enriched["username"] == "manager"


def test_enrich_row_legacy_when_no_username():
    row = {"username": None, "id": 2}
    enriched = _enrich_row(row)
    assert enriched["username"] == "Unknown / Legacy"
    assert enriched["role"] == "Legacy"


# =============================================================
# DASHBOARD STATISTICS
# =============================================================

def test_dashboard_statistics_empty_database():
    stats = get_dashboard_statistics()
    assert stats["total_requests"] == 0
    assert stats["total_optimized_cost"] == 0.0
    assert stats["total_savings"] == 0.0
    assert stats["cache_hit_rate"] == 0.0
    assert stats["savings_percentage"] == 0.0
    assert stats["average_cost_per_request"] == 0.0
    assert stats["average_savings_per_request"] == 0.0
    assert stats["average_complexity"] == 0.0
    assert stats["average_required_capability"] == 0.0
    assert stats["requests_by_user"] == []
    assert stats["model_distribution"] == {
        "small_count": 0,
        "medium_count": 0,
        "large_count": 0,
    }


def test_dashboard_statistics_with_data():
    save_request(
        prompt="Test prompt",
        task_type="simple",
        token_estimate=10,
        complexity=50,
        required_quality=70,
        selected_model="small",
        cache_hit=0,
        optimized_cost=0.001,
        baseline_cost=0.005,
        savings=0.004,
        username="employee",
    )

    stats = get_dashboard_statistics()
    assert stats["total_requests"] == 1
    assert stats["total_optimized_cost"] == 0.001
    assert stats["total_savings"] == 0.004
    assert stats["average_cost_per_request"] == 0.001
    assert stats["average_savings_per_request"] == 0.004
    assert stats["average_complexity"] == 50.0
    assert stats["average_required_capability"] == 70.0


def test_requests_by_user_groups_and_enriches():
    save_request(
        prompt="Manager prompt",
        task_type="coding",
        token_estimate=20,
        complexity=80,
        required_quality=90,
        selected_model="large",
        cache_hit=1,
        optimized_cost=0.01,
        baseline_cost=0.02,
        savings=0.01,
        username="manager",
    )

    save_request(
        prompt="Another employee prompt",
        task_type="simple",
        token_estimate=5,
        complexity=30,
        required_quality=50,
        selected_model="small",
        cache_hit=0,
        optimized_cost=0.0005,
        baseline_cost=0.002,
        savings=0.0015,
        username="employee",
    )

    stats = get_dashboard_statistics()
    by_user = stats["requests_by_user"]

    usernames = {
        entry["username"] for entry in by_user
    }
    assert "manager" in usernames
    assert "employee" in usernames

    for entry in by_user:
        assert "role" in entry
        assert "request_count" in entry
        assert "total_cost" in entry
        assert "total_savings" in entry
        assert "avg_complexity" in entry

    employee_entry = next(
        e for e in by_user if e["username"] == "employee"
    )
    assert employee_entry["role"] == "employee"
    assert employee_entry["request_count"] == 2

    manager_entry = next(
        e for e in by_user if e["username"] == "manager"
    )
    assert manager_entry["role"] == "manager"
    assert manager_entry["request_count"] == 1


def test_requests_by_user_handles_legacy_username():
    connection = sqlite3.connect(database.DATABASE_PATH)
    connection.execute(
        """
        INSERT INTO request_history
        (
            prompt, response, task_type, token_estimate,
            complexity, required_quality, selected_model,
            cache_hit, optimized_cost, baseline_cost,
            savings, username
        )
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            "Legacy prompt", "", "simple", 5,
            20, 40, "small",
            0, 0.0001, 0.0005,
            0.0004, None,
        ),
    )
    connection.commit()
    connection.close()

    stats = get_dashboard_statistics()
    by_user = stats["requests_by_user"]

    usernames = {
        entry["username"] for entry in by_user
    }
    assert "Unknown / Legacy" in usernames

    legacy_entry = next(
        e for e in by_user
        if e["username"] == "Unknown / Legacy"
    )
    assert legacy_entry["role"] == "Legacy"


# =============================================================
# RECENT REQUESTS ENRICHMENT
# =============================================================

def test_recent_requests_enrich_row():
    save_request(
        prompt="Enrichment test",
        task_type="simple",
        token_estimate=10,
        complexity=40,
        required_quality=60,
        selected_model="medium",
        cache_hit=0,
        optimized_cost=0.002,
        baseline_cost=0.008,
        savings=0.006,
        username="employee",
    )

    recent = get_recent_requests(1)
    assert len(recent) == 1
    assert recent[0]["username"] == "employee"
    assert recent[0]["role"] == "employee"


# =============================================================
# MANAGER ANALYTICS API ACCESS
# =============================================================

def test_dashboard_api_returns_analytics(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    payload = response.get_json()
    assert "total_requests" in payload
    assert "total_optimized_cost" in payload
    assert "total_savings" in payload
    assert "average_cost_per_request" in payload
    assert "average_savings_per_request" in payload
    assert "average_complexity" in payload
    assert "average_required_capability" in payload
    assert "requests_by_user" in payload
    assert "model_distribution" in payload


def test_dashboard_api_includes_employee_requests(client, monkeypatch):
    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None: "mocked response",
    )

    client.post(
        "/api/optimize",
        json={
            "prompt": "Manager analytics check",
            "required_quality": 75,
        },
    )

    response = client.get("/api/dashboard")
    payload = response.get_json()
    assert payload["total_requests"] >= 1

    by_user = payload["requests_by_user"]
    usernames = {
        entry["username"] for entry in by_user
    }
    assert "manager" in usernames


def test_employee_denied_api_dashboard(employee_client):
    response = employee_client.get("/api/dashboard")
    assert response.status_code == 403


def test_employee_denied_api_history(employee_client):
    response = employee_client.get("/api/history")
    assert response.status_code == 403


def test_history_api_returns_enriched_rows(client, monkeypatch):
    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None: "mocked response",
    )

    client.post(
        "/api/optimize",
        json={
            "prompt": "History enrichment check",
            "required_quality": 60,
        },
    )

    response = client.get("/api/history?limit=1")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert len(payload["requests"]) >= 1

    row = payload["requests"][0]
    assert "username" in row
    assert "role" in row
