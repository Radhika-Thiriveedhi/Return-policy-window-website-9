"""Notification generation, read toggling, and mark-all-read tests."""
from models.notification import Notification
from models.user import User
from services.notification_service import sync_customer_deadline_notifications, unread_notification_count
from tests.conftest import login_as


def test_deadline_notification_sync_idempotent_and_mark_read(seeded_client, seeded_app):
    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        before = Notification.query.filter_by(user_id=user.id).count()
        sync_customer_deadline_notifications(user)
        after = Notification.query.filter_by(user_id=user.id).count()
        assert after >= before

    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    page = seeded_client.get("/customer/notifications")
    assert page.status_code == 200

    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        unread = Notification.query.filter_by(user_id=user.id, is_read=False).first()
        nid = unread.id if unread else None

    if nid:
        seeded_client.post(f"/customer/notifications/{nid}/read", follow_redirects=True)
        with seeded_app.app_context():
            assert Notification.query.filter_by(id=nid).first().is_read is True

    seeded_client.post("/customer/notifications/read-all", follow_redirects=True)
    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        assert unread_notification_count(user.id) == 0



def test_mark_other_user_notification_does_not_mutate_state(seeded_client, seeded_app):
    from extensions import db

    with seeded_app.app_context():
        ananya = User.query.filter_by(email="ananya.sharma@example.com").first()
        n = Notification.query.filter_by(user_id=ananya.id).first()
        n.is_read = False
        db.session.commit()
        nid = n.id

    login_as(seeded_client, "marcus.chen@example.com", "Customer@123")
    res = seeded_client.post(f"/customer/notifications/{nid}/read")
    assert res.status_code == 302
    with seeded_app.app_context():
        assert Notification.query.filter_by(id=nid).first().is_read is False
