"""Shared seeded Flask fixtures and role login helper for ReturnWindow tests."""

from __future__ import annotations

import pytest

from app import create_app
from extensions import db
from utils.seed import seed_demo_data


def login_as(client, email: str, password: str):
    """Log out any active session before signing in cleanly as the requested role."""
    client.get("/auth/logout", follow_redirects=False)
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


@pytest.fixture()
def seeded_app(tmp_path):
    """Create an isolated Testing app pre-populated with realistic demo records."""
    app = create_app("testing")
    app.config.update(
        UPLOAD_FOLDER=str(tmp_path / "uploads"),
        INVOICE_UPLOAD_FOLDER=str(tmp_path / "uploads" / "invoices"),
        PHOTO_UPLOAD_FOLDER=str(tmp_path / "uploads" / "product_photos"),
        EVIDENCE_UPLOAD_FOLDER=str(tmp_path / "uploads" / "return_evidence"),
    )
    for key in ("UPLOAD_FOLDER", "INVOICE_UPLOAD_FOLDER", "PHOTO_UPLOAD_FOLDER", "EVIDENCE_UPLOAD_FOLDER"):
        import os

        os.makedirs(app.config[key], exist_ok=True)

    with app.app_context():
        db.create_all()
        seed_demo_data()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def seeded_client(seeded_app):
    """Test client bound to the isolated seeded application."""
    return seeded_app.test_client()
