"""
Authentication and role-based access control tests.

Covers:
- login (manager / employee / invalid credentials)
- logout
- backend route protection for both page routes and JSON APIs
- role-aware access for managers and denial for employees/anonymous
- association of the authenticated user with optimized requests
"""
import app as app_module


# =============================================================
# LOGIN
# =============================================================

def test_login_page_rendered_when_anonymous(anonymous_client):

    response = anonymous_client.get("/login")

    assert response.status_code == 200

    assert b"Sign in" in response.data


def test_invalid_password_stays_on_login_page(anonymous_client):

    response = anonymous_client.post(
        "/login",
        data={"username": "manager", "password": "wrong"},
    )

    assert response.status_code == 200

    assert b"Invalid username or password" in response.data


def test_unknown_user_stays_on_login_page(anonymous_client):

    response = anonymous_client.post(
        "/login",
        data={"username": "nobody", "password": "whatever"},
    )

    assert response.status_code == 200

    assert b"Invalid username or password" in response.data


def test_manager_login_redirects_to_dashboard(anonymous_client):

    response = anonymous_client.post(
        "/login",
        data={"username": "manager", "password": "manager123"},
        follow_redirects=False,
    )

    assert response.status_code == 302

    assert response.headers["Location"].endswith("/dashboard")


def test_employee_login_redirects_to_playground(anonymous_client):

    response = anonymous_client.post(
        "/login",
        data={"username": "employee", "password": "employee123"},
        follow_redirects=False,
    )

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]


# =============================================================
# LOGOUT
# =============================================================

def test_logout_clears_session(client):

    # The default client is authenticated as the manager.
    assert client.get("/dashboard").status_code == 200

    response = client.get(
        "/logout", follow_redirects=False,
    )

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]

    # Protected pages now bounce back to login.
    blocked = client.get("/dashboard", follow_redirects=False)

    assert blocked.status_code == 302

    assert "/login" in blocked.headers["Location"]

    # The public landing page is served to the now-anonymous visitor.
    assert client.get("/").status_code == 200


# =============================================================
# MANAGER ACCESS
# =============================================================

def test_manager_can_access_dashboard(client):

    assert client.get("/dashboard").status_code == 200


def test_manager_can_access_simulator(client):

    assert client.get("/simulator").status_code == 200


def test_manager_can_access_history(client):

    assert client.get("/history").status_code == 200


def test_manager_can_access_models(client):

    assert client.get("/models").status_code == 200


def test_manager_can_access_playground(client):

    assert client.get("/playground").status_code == 200


def test_manager_api_dashboard(client):

    assert client.get("/api/dashboard").status_code == 200


def test_manager_api_history(client):

    assert client.get("/api/history").status_code == 200


def test_manager_api_simulate(client):

    response = client.post(
        "/api/simulate",
        json={
            "requests": 10,
            "cache_hit_rate": 0,
            "required_quality": 70,
            "input_tokens": 100,
            "output_tokens": 200,
            "complexity": 50,
                        "task_type": "simple",
        },
    )

    assert response.status_code == 200


# =============================================================
# EMPLOYEE: ALLOWED + DENIAL
# =============================================================

def test_employee_can_access_playground(employee_client):

    assert employee_client.get("/playground").status_code == 200


def test_employee_can_optimize(employee_client, monkeypatch):

    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None: "mocked response",
    )

    response = employee_client.post(
        "/api/optimize",
        json={"prompt": "Explain a tradeoff", "required_quality": 70},
    )

    assert response.status_code == 200

    assert response.get_json()["success"] is True


def test_employee_denied_dashboard(employee_client):

    response = employee_client.get("/", follow_redirects=False)

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]


def test_employee_denied_simulator(employee_client):

    response = employee_client.get("/simulator", follow_redirects=False)

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]


def test_employee_denied_history(employee_client):

    response = employee_client.get("/history", follow_redirects=False)

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]


def test_employee_denied_models(employee_client):

    response = employee_client.get("/models", follow_redirects=False)

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]


def test_employee_denied_api_dashboard(employee_client):

    assert employee_client.get("/api/dashboard").status_code == 403


def test_employee_denied_api_simulate(employee_client):

    response = employee_client.post("/api/simulate", json={})

    assert response.status_code == 403


# =============================================================
# ANONYMOUS DENIAL
# =============================================================

def test_anonymous_blocked_from_dashboard(anonymous_client):

    response = anonymous_client.get("/dashboard", follow_redirects=False)

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]


def test_anonymous_blocked_from_playground(anonymous_client):

    response = anonymous_client.get("/playground", follow_redirects=False)

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]


def test_anonymous_blocked_from_simulator(anonymous_client):

    response = anonymous_client.get("/simulator", follow_redirects=False)

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]


def test_anonymous_blocked_from_history(anonymous_client):

    response = anonymous_client.get("/history", follow_redirects=False)

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]


def test_anonymous_blocked_from_models(anonymous_client):

    response = anonymous_client.get("/models", follow_redirects=False)

    assert response.status_code == 302

    assert "/login" in response.headers["Location"]


def test_anonymous_api_returns_401(anonymous_client):

    assert anonymous_client.get("/api/dashboard").status_code == 401

    assert anonymous_client.get("/api/history").status_code == 401

    assert anonymous_client.post("/api/simulate", json={}).status_code == 401

    assert (
        anonymous_client.post(
            "/api/optimize", json={"prompt": "hi"}
        ).status_code
        == 401
    )


# =============================================================
# REQUEST / USER ASSOCIATION
# =============================================================

def test_optimize_stores_authenticated_username(client, monkeypatch):

    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None: "mocked response",
    )

    captured = {}

    real_save_request = app_module.save_request

    def spy_save_request(*args, **kwargs):

        captured["username"] = kwargs.get("username")

        return real_save_request(*args, **kwargs)

    monkeypatch.setattr(
        app_module, "save_request", spy_save_request,
    )

    response = client.post(
        "/api/optimize",
        json={"prompt": "Hello world from the manager", "required_quality": 70},
    )

    assert response.status_code == 200

    assert captured.get("username") == "manager"


def test_optimize_stores_employee_username(employee_client, monkeypatch):

    monkeypatch.setattr(
        app_module,
        "generate_response",
        lambda prompt, model=None: "mocked response",
    )

    captured = {}

    real_save_request = app_module.save_request

    def spy_save_request(*args, **kwargs):

        captured["username"] = kwargs.get("username")

        return real_save_request(*args, **kwargs)

    monkeypatch.setattr(
        app_module, "save_request", spy_save_request,
    )

    response = employee_client.post(
        "/api/optimize",
        json={"prompt": "Hello world from the employee", "required_quality": 70},
    )

    assert response.status_code == 200

    assert captured.get("username") == "employee"