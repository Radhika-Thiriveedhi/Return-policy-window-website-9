"""SQLAlchemy model mixin, relationship, snapshot, and repr verification."""
from models import Notification, Product, Purchase, ReturnPolicy, ReturnRequest, Shop, User


def test_seeded_models_mixins_and_relationships(seeded_app):
    with seeded_app.app_context():
        cust = User.query.filter_by(email="ananya.sharma@example.com").first()
        assert cust is not None and cust.is_active is True and cust.created_at is not None
        assert len(cust.purchases) >= 4
        assert "ananya" in repr(cust) or str(cust.id) in repr(cust)

        p = Purchase.query.first()
        assert p.created_at is not None and p.updated_at is not None
        assert p.shop is not None and p.product is not None
