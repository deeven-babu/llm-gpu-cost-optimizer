"""Landing page (Phase 10.2) routing tests.

- Anonymous visitors get the landing page at "/"
- Authenticated users are forwarded to their role destination
- The landing page links into the existing /login flow
"""


def test_landing_renders_for_anonymous(anonymous_client):

    response = anonymous_client.get("/")

    assert response.status_code == 200

    assert b"Get Started" in response.data

    assert b"Sign In" in response.data

    assert b"ai-robot.png" in response.data


def test_manager_redirected_from_landing(client):

    response = client.get("/", follow_redirects=False)

    assert response.status_code == 302

    assert response.headers["Location"].endswith("/dashboard")


def test_employee_redirected_from_landing(employee_client):

    response = employee_client.get("/", follow_redirects=False)

    assert response.status_code == 302

    assert "playground" in response.headers["Location"]
