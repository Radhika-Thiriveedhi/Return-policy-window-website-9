"""Flask application factory, security middleware, and blueprint entrypoint for ReturnWindow."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template
from flask_login import current_user

from config import CONFIG_MAP
from extensions import csrf, db, login_manager
from routes import register_blueprints
from services.notification_service import unread_notification_count
from utils.helpers import format_money, format_short_date
from utils.seed import seed_demo_data


def _ensure_directories(app: Flask) -> None:
    """Create runtime instance and upload directories if missing."""
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    for key in (
        "UPLOAD_FOLDER",
        "INVOICE_UPLOAD_FOLDER",
        "PHOTO_UPLOAD_FOLDER",
        "EVIDENCE_UPLOAD_FOLDER",
    ):
        Path(app.config[key]).mkdir(parents=True, exist_ok=True)


def create_app(config_name: str | None = None) -> Flask:
    """Build and configure an isolated ReturnWindow Flask application instance."""
    resolved_env = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(resolved_env, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)
    _ensure_directories(app)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    import models  # noqa: F401 - register SQLAlchemy metadata

    register_blueprints(app)

    @app.context_processor
    def inject_template_globals():
        unread = 0
        if current_user.is_authenticated:
            unread = unread_notification_count(current_user.id)
        return {
            "unread_notifications": unread,
            "current_year": datetime.now().year,
            "format_money": format_money,
            "format_short_date": format_short_date,
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return response

    @app.errorhandler(403)
    def forbidden_error(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()
        if app.config.get("AUTO_SEED_DEMO", False):
            seed_demo_data()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
