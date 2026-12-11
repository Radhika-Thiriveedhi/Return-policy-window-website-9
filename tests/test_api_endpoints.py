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



def test_phase2_diagnostic_apis_and_permissions(seeded_client, seeded_app):
    from models.purchase import Purchase
    from models.user import User

    pub_stats = seeded_client.get("/api/policies/public-stats")
    assert pub_stats.status_code == 200 and pub_stats.get_json()["status"] == "ok"

    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    nc = seeded_client.get("/customer/api/notifications-count")
    assert nc.status_code == 200 and "unread" in nc.get_json()
    assert seeded_client.get("/shop/api/requests-summary").status_code == 403
    assert seeded_client.get("/admin/api/requests-breakdown").status_code == 403

    with seeded_app.app_context():
        uid = User.query.filter_by(email="ananya.sharma@example.com").first().id
        pid = Purchase.query.filter_by(user_id=uid).first().id

    elig = seeded_client.get(f"/returns/api/eligibility-check/{pid}")
    assert elig.status_code == 200 and "checks" in elig.get_json()
    assert seeded_client.get("/returns/api/eligibility-check/999999").status_code == 404



def test_shop_and_admin_request_breakdown_apis(seeded_client):
    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    sr = seeded_client.get("/shop/api/requests-summary")
    assert sr.status_code == 200 and "by_status" in sr.get_json()

    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    ar = seeded_client.get("/admin/api/requests-breakdown")
    assert ar.status_code == 200 and "by_status" in ar.get_json()
