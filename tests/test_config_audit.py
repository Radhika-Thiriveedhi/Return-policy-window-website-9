"""Environment configuration profile and secret auditing tests."""
from app import create_app
from config import CONFIG_MAP, audit_environment_config


def test_config_profiles_and_production_secret_audit():
    assert "development" in CONFIG_MAP and "testing" in CONFIG_MAP and "production" in CONFIG_MAP
    prod_warnings = audit_environment_config("production")
    assert any("SECRET_KEY" in w for w in prod_warnings)
    assert audit_environment_config("testing") == []



def test_app_factory_error_handlers_return_custom_status_codes(seeded_client):
    res_404 = seeded_client.get("/non-existent-returnwindow-route")
    assert res_404.status_code == 404
