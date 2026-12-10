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
