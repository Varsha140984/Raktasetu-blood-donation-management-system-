"""Application configuration and domain constants."""

import os


BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Default Flask configuration suitable for local dev and AWS EC2 deployment."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "bdms-dev-secret-key-change-in-production")
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", os.path.join(BASE_DIR, "instance", "blood_donation.db")
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"

    BRAND_NAME = "RaktaSetu"
    APP_NAME = "RaktaSetu — Blood Donation Management System"
    BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
    GENDERS = ("Male", "Female", "Other")
    REQUEST_STATUSES = ("Pending", "Approved", "Fulfilled", "Rejected")
    URGENCY_LEVELS = ("Normal", "Urgent", "Critical")
    APPOINTMENT_STATUSES = ("Confirmed", "Completed", "Cancelled")
    DEFAULT_SLOT_CAPACITY = 5

    DEFAULT_ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@bdms.org")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@123")
