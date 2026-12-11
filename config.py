"""Application configuration profiles for ReturnWindow."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_ROOT = BASE_DIR / "uploads"


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "returnwindow-dev-secret-key-change-in-prod")

    # Database
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'returnwindow.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    WTF_CSRF_TIME_LIMIT = 3600

    # File Uploads
    UPLOAD_FOLDER = str(UPLOAD_ROOT)
    INVOICE_UPLOAD_FOLDER = str(UPLOAD_ROOT / "invoices")
    PHOTO_UPLOAD_FOLDER = str(UPLOAD_ROOT / "product_photos")
    EVIDENCE_UPLOAD_FOLDER = str(UPLOAD_ROOT / "return_evidence")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB per request

    ALLOWED_INVOICE_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Domain Defaults
    DEFAULT_TIMEZONE = os.environ.get("RETURNWINDOW_DEFAULT_TZ", "Asia/Kolkata")
    EXPIRING_SOON_DAYS = int(os.environ.get("EXPIRING_SOON_DAYS", "3"))
    AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "true").lower() == "true"


class DevelopmentConfig(Config):
    """Local development settings."""

    DEBUG = True


class TestingConfig(Config):
    """Isolated test configuration using in-memory or temporary SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    AUTO_SEED_DEMO = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


class ProductionConfig(Config):
    """Production configuration expecting explicit secret and database env vars."""

    DEBUG = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}



def audit_environment_config(env_name: str | None = None) -> list[str]:
    """Return security configuration warnings for the selected environment profile."""
    profile = (env_name or os.environ.get("FLASK_ENV", "development")).lower()
    cfg = CONFIG_MAP.get(profile, DevelopmentConfig)
    warnings: list[str] = []
    if profile == "production":
        if "dev-secret" in cfg.SECRET_KEY:
            warnings.append("Default development SECRET_KEY is active in production.")
        if not cfg.SESSION_COOKIE_SECURE:
            warnings.append("SESSION_COOKIE_SECURE should be enabled under HTTPS production.")
    return warnings
