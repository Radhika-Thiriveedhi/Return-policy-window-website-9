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



def test_customer_shop_return_and_admin_json_apis(seeded_client):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    c_sum = seeded_client.get("/customer/api/summary")
    assert c_sum.status_code == 200 and c_sum.get_json()["total"] >= 4
    assert seeded_client.get("/customer/api/purchases").get_json()["count"] >= 4
    assert seeded_client.get("/returns/api/my-tickets").status_code == 200
    assert seeded_client.get("/shop/api/overview").status_code == 403
    assert seeded_client.get("/admin/api/overview").status_code == 403

    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    assert seeded_client.get("/shop/api/overview").get_json()["products"] >= 1
    assert seeded_client.get("/shop/api/policies").get_json()["count"] >= 1

    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    assert seeded_client.get("/admin/api/overview").get_json()["users"] >= 7
    assert seeded_client.get("/admin/api/shops").get_json()["count"] >= 4
