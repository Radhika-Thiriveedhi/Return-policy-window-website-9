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



def test_shop_product_policy_notification_reprs(seeded_app):
    with seeded_app.app_context():
        shop = Shop.query.first()
        prod = Product.query.first()
        pol = ReturnPolicy.query.first()
        req = ReturnRequest.query.first()
        notif = Notification.query.first()
        assert shop.is_active is True and shop.shop_name in repr(shop)
        assert prod.product_name in repr(prod)
        assert pol.refund_type_label != ""
        assert req is None or req.reason_label != ""
        assert notif is None or str(notif.user_id) in repr(notif)
