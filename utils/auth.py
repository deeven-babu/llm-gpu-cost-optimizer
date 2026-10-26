"""
Demo authentication and role-based access control.

Two demo accounts backed by Flask sessions:

    manager  / manager123   -> role "manager"
    employee / employee123  -> role "employee"

Authorization is enforced at the backend:

    - manager role  : all analytics pages + APIs
    - employee role : Prompt Playground only

API routes (path starts with "/api/") receive JSON
401/403 responses; page routes receive redirects
(anonymous -> /login, unauthorized -> /playground).

This module intentionally contains no networking or
remote-execution logic; all models run locally.
"""

from functools import wraps

from flask import (
    jsonify,
    redirect,
    request,
    session,
    url_for,
)


DEMO_USERS = {
    "manager": {
        "password": "manager123",
        "role": "manager",
        "display_name": "Manager",
    },

    "employee": {
        "password": "employee123",
        "role": "employee",
        "display_name": "Employee",
    },
}


def authenticate(username, password):
    """
    Validate a demo account. Returns a safe user dict
    (never the password) or None.
    """
    record = DEMO_USERS.get(
        str(username or "").strip().lower()
    )

    if record is None:
        return None

    if str(password or "") != record["password"]:
        return None

    return {
        "username": str(username).strip().lower(),
        "role": record["role"],
        "display_name": record["display_name"],
    }


def get_current_user():
    """
    Return the session user dict, or None when anonymous.
    """
    user = session.get("user")

    return user if isinstance(user, dict) else None


def _wants_json():
    return request.path.startswith("/api/")


def role_required(*roles):
    """
    Backend route protection decorator.

    Usage:

        @role_required("manager")
        @role_required("manager", "employee")
    """

    def decorator(view):

        @wraps(view)
        def wrapped(*args, **kwargs):

            user = get_current_user()

            if user is None:

                if _wants_json():

                    return jsonify({
                        "success": False,
                        "error":
                            "Authentication required. "
                            "Please log in.",
                    }), 401

                return redirect(
                    url_for("login")
                )

            if roles and user.get("role") not in roles:

                if _wants_json():

                    return jsonify({
                        "success": False,
                        "error":
                            "Manager role required "
                            "for this resource.",
                    }), 403

                return redirect(
                    url_for("playground")
                )

            return view(*args, **kwargs)

        return wrapped

    return decorator