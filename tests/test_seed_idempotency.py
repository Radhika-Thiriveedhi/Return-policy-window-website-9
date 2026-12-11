"""Verify demo seeder executes idempotently without duplicating rows."""
from models import Product, Purchase, ReturnPolicy, Shop, User
from utils.seed import seed_demo_data


def _table_counts() -> dict[str, int]:
    return {
        "users": User.query.count(),
        "shops": Shop.query.count(),
        "products": Product.query.count(),
        "policies": ReturnPolicy.query.count(),
        "purchases": Purchase.query.count(),
    }


def test_seed_demo_data_is_idempotent(seeded_app):
    with seeded_app.app_context():
        before = _table_counts()
        seed_demo_data()
        after = _table_counts()
        assert before == after
        assert before["users"] >= 7 and before["shops"] >= 4 and before["policies"] >= 5


def test_seeded_shops_each_have_default_policy(seeded_app):
    with seeded_app.app_context():
        for shop in Shop.query.all():
            defaults = ReturnPolicy.query.filter_by(shop_id=shop.id, is_default=True).count()
            assert defaults >= 1



def test_seeded_purchases_have_locked_snapshots(seeded_app):
    with seeded_app.app_context():
        for p in Purchase.query.all():
            assert p.computed_deadline_date is not None and p.snapshot_policy_title != ""
