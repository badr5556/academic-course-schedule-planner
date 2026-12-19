import pytest

from src.app import create_app
from src.database import db as db_module
from src.database import seed as seed_module
from src.models.audit_logger import fetch_audit_logs, record_audit_event


@pytest.fixture
def audit_app(tmp_path):
    orig_db_path = getattr(db_module, "DB_PATH", None)
    orig_seed_path = getattr(seed_module, "DB_PATH", None)
    orig_singleton_path = db_module.DatabaseConnection().db_path
    temp_db = str(tmp_path / "test_audit_log.db")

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


def test_audit_blueprint_and_auth_guards(audit_app):
    assert "audit" in audit_app.blueprints
    client = audit_app.test_client()

    assert client.get("/admin/audit-logs").status_code == 302
    assert client.get("/api/admin/audit-logs").status_code == 401
    assert client.get("/admin/audit-logs/export").status_code == 302

    with client.session_transaction() as sess:
        sess["user_id"] = "stu-test-1"
        sess["email"] = "student@example.com"
        sess["role"] = "Student"

    assert client.get("/admin/audit-logs").status_code == 403
    assert client.get("/api/admin/audit-logs").status_code == 403
    assert client.get("/admin/audit-logs/export").status_code == 403

    conn = db_module.get_db_connection()
    try:
        denied_logs = fetch_audit_logs(conn, status="DENIED")
        assert len(denied_logs) >= 1
        assert denied_logs[0]["action"] == "ACCESS_DENIED"
    finally:
        conn.close()


def test_admin_can_view_filter_and_export_audit_logs(audit_app):
    record_audit_event(
        action="ADMIN_ADD_COURSE",
        status="SUCCESS",
        http_method="POST",
        path="/admin/courses/add",
        status_code=302,
        actor_user_id="adm-1",
        actor_email="admin@example.com",
        actor_role="SystemAdmin",
        ip_address="127.0.0.1",
        details={"courseCode": "CS499", "password": "MUST_NOT_BE_LOGGED"},
    )
    record_audit_event(
        action="AUTH_LOGIN_FAILED",
        status="FAILURE",
        http_method="POST",
        path="/login",
        status_code=200,
        actor_email="wrong@example.com",
        ip_address="127.0.0.1",
        details={"email": "wrong@example.com", "two_fa_code": "246810"},
    )

    client = audit_app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = "adm-1"
        sess["email"] = "admin@example.com"
        sess["name"] = "System Admin"
        sess["role"] = "SystemAdmin"

    page = client.get("/admin/audit-logs")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "ADMIN_ADD_COURSE" in html
    assert "CS499" in html
    assert "MUST_NOT_BE_LOGGED" not in html
    assert "246810" not in html

    api = client.get("/api/admin/audit-logs?action=ADMIN_ADD_COURSE&status=SUCCESS")
    assert api.status_code == 200
    payload = api.get_json()
    assert len(payload["logs"]) == 1
    assert payload["logs"][0]["action"] == "ADMIN_ADD_COURSE"
    assert payload["summary"]["total"] >= 2

    export = client.get("/admin/audit-logs/export?action=ADMIN_ADD_COURSE")
    assert export.status_code == 200
    assert "text/csv" in export.content_type
    assert "ADMIN_ADD_COURSE" in export.get_data(as_text=True)


def test_failed_login_hook_logs_without_leaking_secrets(audit_app):
    client = audit_app.test_client()
    client.post(
        "/login",
        data={
            "email": "ghost@example.com",
            "password": "SuperSecretPassword!",
            "two_fa_code": "999999",
        },
    )

    conn = db_module.get_db_connection()
    try:
        logs = fetch_audit_logs(conn, action="AUTH_LOGIN_FAILED")
        assert len(logs) >= 1
        assert logs[0]["actorEmail"] == "ghost@example.com"
        assert "SuperSecretPassword!" not in (logs[0]["details"] or "")
        assert "999999" not in (logs[0]["details"] or "")
    finally:
        conn.close()