"""Verify demo seeder executes idempotently without duplicating rows."""
from models import Product, Purchase, ReturnPolicy, Shop, User
from utils.seed import seed_demo_data


def test_seed_demo_data_is_idempotent(seeded_app):
    with seeded_app.app_context():
        before = (
            User.query.count(),
            Shop.query.count(),
            Product.query.count(),
            ReturnPolicy.query.count(),
            Purchase.query.count(),
        )
        seed_demo_data()
        after = (
            User.query.count(),
            Shop.query.count(),
            Product.query.count(),
            ReturnPolicy.query.count(),
            Purchase.query.count(),
        )
        assert before == after
        assert before[0] >= 7 and before[1] >= 4 and before[3] >= 5
