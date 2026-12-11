"""Isolated in-memory runtime smoke verification runner for ReturnWindow."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import create_app
from extensions import db
from models import Product, Purchase, ReturnPolicy, ReturnRequest, Shop, User
from utils.seed import seed_demo_data


def run_smoke_verification() -> dict[str, int]:
    """Boot an in-memory Testing app, seed demo data, and probe key routes."""
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        seed_demo_data()
        stats = {
            "users": User.query.count(),
            "shops": Shop.query.count(),
            "products": Product.query.count(),
            "policies": ReturnPolicy.query.count(),
            "purchases": Purchase.query.count(),
            "return_requests": ReturnRequest.query.count(),
        }

    client = app.test_client()
    assert client.get("/health").status_code == 200
    assert client.get("/api/overview").status_code == 200
    assert client.get("/api/policies/public-stats").status_code == 200
    assert client.post("/api/simulate-deadline", json={"purchase_date": "2026-12-01", "return_days": 7}).status_code == 200
    assert client.get("/admin/api/overview").status_code == 302
    login = client.post("/auth/login", data={"email": "admin@returnwindow.app", "password": "Admin@123"}, follow_redirects=True)
    assert login.status_code == 200
    assert client.get("/admin/api/overview").status_code == 200
    assert client.get("/admin/reports/export.csv").status_code == 200
    assert client.get("/admin/api/requests-breakdown").status_code == 200
    return stats


if __name__ == "__main__":
    result = run_smoke_verification()
    print(f"ReturnWindow smoke verification passed: {result}")
