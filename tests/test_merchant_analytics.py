"""Regression tests for merchant catalog, payout analytics, APIs, and date guards."""
from datetime import date, timedelta

from models import ReturnRequest, Shop
from services.eligibility_service import summarize_refund_payouts
from services.policy_service import summarize_shop_catalog
from tests.conftest import login_as


def test_summarize_shop_catalog_and_refund_payouts(seeded_app):
    with seeded_app.app_context():
        shop = Shop.query.first()
        cat = summarize_shop_catalog(shop.id)
        assert cat["shop_id"] == shop.id
        assert cat["total_products"] == cat["active_products"] + cat["inactive_products"]

        empty_payout = summarize_refund_payouts([])
        assert empty_payout == {"total_requests": 0, "approved_or_refunded": 0, "total_payout": 0.0, "approval_rate_pct": 0.0}
        reqs = ReturnRequest.query.all()
        populated = summarize_refund_payouts(reqs)
        assert populated["total_requests"] == len(reqs)
        assert 0.0 <= populated["approval_rate_pct"] <= 100.0



def test_shop_catalog_and_refund_metrics_apis_rbac(seeded_client):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    assert seeded_client.get("/shop/api/catalog").status_code == 403
    assert seeded_client.get("/shop/api/refund-metrics").status_code == 403

    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    cat_res = seeded_client.get("/shop/api/catalog")
    assert cat_res.status_code == 200
    assert "products" in cat_res.get_json() and cat_res.get_json()["total_products"] >= 1

    met_res = seeded_client.get("/shop/api/refund-metrics")
    assert met_res.status_code == 200 and "approval_rate_pct" in met_res.get_json()
