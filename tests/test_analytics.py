import pytest
import src.database.db as db_module
import src.database.seed as seed_module
from src.app import create_app


@pytest.fixture
def test_app(tmp_path):
    original_db_path = db_module.DB_PATH
    original_seed_db_path = seed_module.DB_PATH
    temp_db = str(tmp_path / "test_analytics.db")

    db_module.DB_PATH = temp_db
    seed_module.DB_PATH = temp_db
    seed_module.init_db()

    app = create_app()
    app.config["TESTING"] = True
    try:
        yield app
    finally:
        db_module.DB_PATH = original_db_path
        seed_module.DB_PATH = original_seed_db_path


def test_analytics_requires_admin_access(test_app):
    client = test_app.test_client()

    # Unauthenticated requests must be blocked
    assert client.get("/admin/analytics").status_code == 302
    assert client.get("/api/admin/analytics").status_code == 401

    # Non-admin role (Student) must receive 403 Forbidden
    with client.session_transaction() as sess:
        sess["user_id"] = "STU-TEST"
        sess["role"] = "Student"

    assert client.get("/admin/analytics").status_code == 403
    assert client.get("/api/admin/analytics").status_code == 403


def test_analytics_api_returns_expected_summary(test_app):
    client = test_app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = "ADM-TEST"
        sess["role"] = "SystemAdmin"

    res = client.get("/api/admin/analytics")
    assert res.status_code == 200
    data = res.get_json()

    expected_keys = {
        "overview",
        "schedule_statuses",
        "top_courses",
        "waitlist_hotspots",
        "students_by_major",
        "near_full_sections",
    }
    assert expected_keys.issubset(data.keys())
    assert data["overview"]["courses_count"] > 0
    assert data["overview"]["sections_count"] > 0
    assert 0.0 <= data["overview"]["occupancy_rate"] <= 100.0


def test_analytics_page_renders_for_admin(test_app):
    client = test_app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = "ADM-TEST"
        sess["role"] = "SystemAdmin"

    res = client.get("/admin/analytics")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "SystemAdmin Analytics Dashboard" in html
    assert "Total Courses" in html
    assert "Top Enrolled Courses" in html