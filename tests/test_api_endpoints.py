"""Integration tests for public, customer, shop, return, and admin JSON endpoints."""
from tests.conftest import login_as


def test_public_health_overview_and_simulator_apis(seeded_client):
    h = seeded_client.get("/health")
    assert h.status_code == 200 and h.get_json()["status"] == "ok"

    ov = seeded_client.get("/api/overview")
    assert ov.status_code == 200
    data = ov.get_json()
    assert data["verified_shops"] >= 3 and data["active_policies"] >= 4

    sim = seeded_client.post(
        "/api/simulate-deadline",
        json={"purchase_date": "2026-12-01", "return_days": 10, "day_type": "calendar"},
    )
    assert sim.status_code == 200 and sim.get_json()["deadline_date"] == "2026-12-11"
