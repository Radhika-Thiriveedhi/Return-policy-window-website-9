"""Security header, redirect containment, upload safety, and CSV neutralization tests."""
from app import create_app


def test_http_security_headers_present_on_responses():
    app = create_app("testing")
    client = app.test_client()
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "geolocation=()" in res.headers.get("Permissions-Policy", "")
    assert res.headers.get("Cross-Origin-Opener-Policy") == "same-origin"



def test_safe_redirect_blocks_protocol_relative_and_backslash_urls():
    from app import create_app
    from utils.helpers import is_safe_redirect_url

    app = create_app("testing")
    with app.test_request_context("/auth/login"):
        assert is_safe_redirect_url("/customer/dashboard") is True
        assert is_safe_redirect_url("//evil.example.com/phish") is False
        assert is_safe_redirect_url("/\\evil.example.com") is False
        assert is_safe_redirect_url("https://evil.example.com") is False



def test_purchase_js_contains_zero_innerhtml_sinks():
    from pathlib import Path

    js_text = Path("static/js/purchase.js").read_text(encoding="utf-8")
    assert ".innerHTML" not in js_text
    assert "replaceChildren" in js_text



def test_sanitize_csv_cell_neutralizes_formulas():
    from utils.validators import sanitize_csv_cell

    assert sanitize_csv_cell("=HYPERLINK('http://evil')") == "'=HYPERLINK('http://evil')"
    assert sanitize_csv_cell("+CMD()") == "'+CMD()"
    assert sanitize_csv_cell("-10") == "'-10"
    assert sanitize_csv_cell("@SUM") == "'@SUM"
    assert sanitize_csv_cell("Normal Seller") == "Normal Seller"
    assert sanitize_csv_cell(None) == ""



def test_admin_csv_export_neutralizes_injected_seller_formula(seeded_client, seeded_app):
    from extensions import db
    from models.purchase import Purchase
    from models.shop import Shop
    from tests.conftest import login_as

    with seeded_app.app_context():
        p = Purchase.query.first()
        p.shop.shop_name = "=CMD('calc')"
        db.session.commit()

    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    res = seeded_client.get("/admin/reports/export.csv")
    assert res.status_code == 200
    assert b"'=CMD('calc')" in res.data



def test_sanitize_csv_cell_prefixes_tab_and_cr():
    from utils.validators import sanitize_csv_cell

    assert sanitize_csv_cell("\t=1+1") == "'\t=1+1"
    assert sanitize_csv_cell("\r@SUM(A1)") == "'\r@SUM(A1)"



def test_all_static_js_files_have_zero_innerhtml_sinks():
    from pathlib import Path

    for js_file in Path("static/js").glob("*.js"):
        assert ".innerHTML" not in js_file.read_text(encoding="utf-8")



def test_other_customer_eligibility_check_api_blocked_403(seeded_client, seeded_app):
    from models.purchase import Purchase
    from models.user import User
    from tests.conftest import login_as

    with seeded_app.app_context():
        uid = User.query.filter_by(email="ananya.sharma@example.com").first().id
        pid = Purchase.query.filter_by(user_id=uid).first().id

    login_as(seeded_client, "marcus.chen@example.com", "Customer@123")
    assert seeded_client.get(f"/returns/api/eligibility-check/{pid}").status_code == 403
