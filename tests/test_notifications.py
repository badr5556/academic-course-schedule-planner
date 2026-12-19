import pytest

from src.app import create_app
from src.database import db as db_module
from src.database import seed as seed_module
from src.models.notification_service import create_notification


@pytest.fixture
def notif_app(tmp_path):
    orig_db_path = getattr(db_module, "DB_PATH", None)
    orig_seed_path = getattr(seed_module, "DB_PATH", None)
    orig_singleton_path = db_module.DatabaseConnection().db_path
    temp_db = str(tmp_path / "test_notifications.db")

    if hasattr(db_module, "DB_PATH"):
        db_module.DB_PATH = temp_db
    if hasattr(seed_module, "DB_PATH"):
        seed_module.DB_PATH = temp_db
    db_module.DatabaseConnection().db_path = temp_db

    seed_module.init_db()
    app = create_app()
    app.config["TESTING"] = True

    try:
        yield app
    finally:
        if hasattr(db_module, "DB_PATH") and orig_db_path is not None:
            db_module.DB_PATH = orig_db_path
        if hasattr(seed_module, "DB_PATH") and orig_seed_path is not None:
            seed_module.DB_PATH = orig_seed_path
        db_module.DatabaseConnection().db_path = orig_singleton_path


def _get_seeded_user(role):
    conn = db_module.get_db_connection()
    try:
        row = conn.execute(
            "SELECT userId, name, email, role FROM USERS WHERE role = ? LIMIT 1",
            (role,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def test_notifications_blueprint_and_auth_guards(notif_app):
    assert "notifications" in notif_app.blueprints
    client = notif_app.test_client()

    assert client.get("/notifications").status_code == 302
    assert client.get("/api/notifications").status_code == 401
    assert client.post("/api/notifications/read-all").status_code == 401
    assert client.post("/api/notifications/broadcast", json={}).status_code == 401


def test_user_notifications_list_mark_read_and_idor_protection(notif_app):
    student = _get_seeded_user("Student")
    advisor = _get_seeded_user("AcademicAdvisor")

    stu_notif_1 = create_notification(
        user_id=student["userId"],
        category="Schedule",
        title="Schedule Approved",
        message="Your Fall schedule was approved by your advisor.",
    )
    stu_notif_2 = create_notification(
        user_id=student["userId"],
        category="Deadline",
        title="Add/Drop Deadline",
        message="Add/Drop closes this Thursday at 11:59 PM.",
    )
    adv_notif = create_notification(
        user_id=advisor["userId"],
        category="Exception",
        title="New Exception Request",
        message="A student submitted a CreditOverload request.",
    )
    assert stu_notif_1 and stu_notif_2 and adv_notif

    client = notif_app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = student["userId"]
        sess["email"] = student["email"]
        sess["name"] = student["name"]
        sess["role"] = student["role"]

    page = client.get("/notifications")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Schedule Approved" in html
    assert "Add/Drop Deadline" in html
    assert "New Exception Request" not in html

    api = client.get("/api/notifications")
    assert api.status_code == 200
    data = api.get_json()
    assert data["unread_count"] == 2
    assert len(data["notifications"]) == 2

    # IDOR check: student cannot mark advisor's notification as read
    idor_resp = client.post(f"/api/notifications/{adv_notif}/read")
    assert idor_resp.status_code == 404

    # Mark single notification read
    mark_one = client.post(f"/api/notifications/{stu_notif_1}/read")
    assert mark_one.status_code == 200
    assert mark_one.get_json()["unread_count"] == 1

    # Filter unread only
    unread_only = client.get("/api/notifications?unread=1")
    assert unread_only.status_code == 200
    assert len(unread_only.get_json()["notifications"]) == 1

    # Mark all read
    mark_all = client.post("/api/notifications/read-all")
    assert mark_all.status_code == 200
    assert mark_all.get_json()["unread_count"] == 0


def test_deadline_alert_broadcast_rbac_and_delivery(notif_app):
    student = _get_seeded_user("Student")
    admin = _get_seeded_user("SystemAdmin")

    client = notif_app.test_client()

    # Student must be blocked from broadcasting alerts
    with client.session_transaction() as sess:
        sess["user_id"] = student["userId"]
        sess["email"] = student["email"]
        sess["name"] = student["name"]
        sess["role"] = "Student"

    blocked = client.post(
        "/api/notifications/broadcast",
        json={
            "target_role": "Student",
            "category": "Deadline",
            "title": "Unauthorized Broadcast",
            "message": "Should fail",
        },
    )
    assert blocked.status_code == 403

    # Admin can broadcast deadline alert to all Students
    with client.session_transaction() as sess:
        sess["user_id"] = admin["userId"]
        sess["email"] = admin["email"]
        sess["name"] = admin["name"]
        sess["role"] = "SystemAdmin"

    sent = client.post(
        "/api/notifications/broadcast",
        json={
            "target_role": "Student",
            "category": "Deadline",
            "title": "Registration Closes Soon",
            "message": "Finalize your schedule before Friday 5:00 PM.",
        },
    )
    assert sent.status_code == 201
    assert sent.get_json()["sent_count"] >= 1

    # Verify Student received the broadcast
    with client.session_transaction() as sess:
        sess["user_id"] = student["userId"]
        sess["email"] = student["email"]
        sess["name"] = student["name"]
        sess["role"] = "Student"

    inbox = client.get("/api/notifications?category=Deadline")
    assert inbox.status_code == 200
    titles = [n["title"] for n in inbox.get_json()["notifications"]]
    assert "Registration Closes Soon" in titles