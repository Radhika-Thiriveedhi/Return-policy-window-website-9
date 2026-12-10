"""Cross-role RBAC enforcement matrix across customer, shop, return, and admin routes."""
from tests.conftest import login_as


def test_anonymous_users_redirect_to_login_across_portals(seeded_client):
    for url in (
        "/customer/dashboard",
        "/customer/my-purchases",
        "/shop/dashboard",
        "/shop/policies",
        "/returns/status",
        "/admin/dashboard",
        "/admin/users",
        "/admin/reports/export.csv",
    ):
        res = seeded_client.get(url, follow_redirects=False)
        assert res.status_code == 302
        assert "/auth/login" in res.headers.get("Location", "")



def test_role_isolation_blocks_cross_role_mutations(seeded_client):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    for forbidden in ("/shop/dashboard", "/shop/policies/add", "/admin/dashboard", "/admin/reports/export.csv"):
        assert seeded_client.get(forbidden).status_code == 403
    assert seeded_client.post("/admin/users/1/toggle").status_code == 403

    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    for forbidden in ("/customer/dashboard", "/admin/dashboard", "/admin/shops"):
        assert seeded_client.get(forbidden).status_code == 403
    assert seeded_client.post("/admin/shops/1/verify").status_code == 403
