"""Authentication, password hashing, CSRF protection, and role decorators."""

from functools import wraps
import secrets
from flask import abort, flash, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password: str) -> str:
    """Generate a secure salted password hash."""
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    return check_password_hash(password_hash, password)


def get_csrf_token() -> str:
    """Return or create a per-session CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> None:
    """Abort with 403 if a POST/PUT/DELETE request fails CSRF validation."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        session_token = session.get("_csrf_token")
        form_token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if not session_token or not form_token or not secrets.compare_digest(
            session_token, form_token
        ):
            abort(403, description="Invalid or missing security token. Please refresh and try again.")


def login_donor(donor_row) -> None:
    """Establish an authenticated donor session."""
    csrf = session.get("_csrf_token")
    session.clear()
    if csrf:
        session["_csrf_token"] = csrf
    session["user_id"] = donor_row["id"]
    session["user_role"] = "donor"
    session["user_name"] = donor_row["full_name"]
    session["user_email"] = donor_row["email"]


def login_admin(admin_row) -> None:
    """Establish an authenticated admin session."""
    csrf = session.get("_csrf_token")
    session.clear()
    if csrf:
        session["_csrf_token"] = csrf
    session["user_id"] = admin_row["id"]
    session["user_role"] = "admin"
    session["user_name"] = admin_row["name"]
    session["user_email"] = admin_row["email"]


def logout_user() -> None:
    """Clear current user session."""
    session.clear()


def donor_required(view_func):
    """Ensure the current session belongs to a logged-in donor."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if session.get("user_role") != "donor" or not session.get("user_id"):
            flash("Please log in as a donor to access your dashboard.", "warning")
            return redirect(url_for("donor_login"))
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    """Ensure the current session belongs to a logged-in admin."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if session.get("user_role") != "admin" or not session.get("user_id"):
            flash("Administrator authentication is required.", "warning")
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)

    return wrapped
