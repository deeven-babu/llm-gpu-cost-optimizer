import sqlite3
import tempfile
from pathlib import Path

import pytest

import utils.cache as cache
import utils.database as database


TEST_DATABASE = Path(tempfile.mkdtemp(prefix="llmgpu-tests-")) / "optimizer.db"
database.DATABASE_PATH = str(TEST_DATABASE)
cache.DATABASE_PATH = str(TEST_DATABASE)

from app import app  # noqa: E402

# Demo credentials mirror utils.auth.DEMO_USERS. They exist so the shared
# test client can be pre-authenticated without hard-coding passwords in
# every route/API test.
DEMO_MANAGER = {"username": "manager", "password": "manager123"}
DEMO_EMPLOYEE = {"username": "employee", "password": "employee123"}


def _reset_database():
    """(Re)initialize the test database and clear request/cache tables."""
    database.initialize_database()
    connection = sqlite3.connect(database.DATABASE_PATH)
    connection.execute("DELETE FROM request_history")
    connection.execute("DELETE FROM prompt_cache")
    connection.commit()
    connection.close()


def _login(test_client, credentials):
    """Authenticate a test client against the demo login route."""
    return test_client.post(
        "/login",
        data=credentials,
        follow_redirects=False,
    )


@pytest.fixture()
def anonymous_client():
    """A test client with no authenticated session."""
    app.config.update(TESTING=True)
    _reset_database()
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture()
def client():
    """Default test client, already authenticated as the demo manager.

    Most existing route/API tests assume an authenticated session, so the
    default ``client`` fixture logs in as the manager. Use the
    ``anonymous_client`` and ``employee_client`` fixtures to exercise login,
    logout, and role-based access-control behavior.
    """
    app.config.update(TESTING=True)
    _reset_database()
    with app.test_client() as test_client:
        _login(test_client, DEMO_MANAGER)
        yield test_client


@pytest.fixture()
def employee_client():
    """A test client authenticated as the demo employee."""
    app.config.update(TESTING=True)
    _reset_database()
    with app.test_client() as test_client:
        _login(test_client, DEMO_EMPLOYEE)
        yield test_client