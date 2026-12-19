import pytest
from src.database.db import DatabaseConnection
from src.models.user import Student, AcademicAdvisor, SystemAdmin
from src.models.user_factory import UserFactory
from src.models.course import CourseSection
from src.models.academic import Schedule


# 1. Singleton Pattern Test
def test_singleton_database_connection():
    db1 = DatabaseConnection()
    db2 = DatabaseConnection()
    assert db1 is db2

    conn = db1.get_connection()
    count = conn.execute("SELECT COUNT(*) FROM COURSES").fetchone()[0]
    conn.close()
    assert count >= 45


# 2. Factory Pattern Test
def test_user_factory_creates_correct_roles():
    student = UserFactory.create_user(
        "Student",
        userId="U1", name="Ali", email="ali@zc.edu", password="123",
        studentId="202499999", advisorId="ADV-01", major="Software Development"
    )
    advisor = UserFactory.create_user(
        "AcademicAdvisor",
        userId="U2", name="Dr. Mona", email="mona@zc.edu", password="123",
        advisorId="ADV-99", department="CSAI"
    )
    admin = UserFactory.create_user(
        "SystemAdmin",
        userId="U3", name="Admin", email="adm@zc.edu", password="123",
        adminId="ADM-99"
    )

    assert isinstance(student, Student)
    assert isinstance(advisor, AcademicAdvisor)
    assert isinstance(admin, SystemAdmin)

    with pytest.raises(ValueError):
        UserFactory.create_user("InvalidRole")


# 3. Model Test: Student GPA Calculation
def test_student_model_calculate_gpa():
    student = Student(
        "U1", "Youssef", "y@zc.edu", "123",
        "202400101", "ADV-01", "Software Development"
    )
    records = [
        {"grade": "A", "credits": 3},
        {"grade": "B", "credits": 3},
    ]
    assert student.calculateGPA(records) == 3.5


# 4. Model Test: CourseSection Capacity
def test_course_section_capacity():
    full_sec = CourseSection("S1", "CSAI 203", "Mon", "4-6 PM", "G0011D", "Dr. Rakha", 25, 25)
    open_sec = CourseSection("S2", "CSAI 203", "Mon", "8-10 AM", "G014-E", "Dr. Rakha", 25, 18)

    assert full_sec.is_full() is True
    assert full_sec.available_seats() == 0
    assert open_sec.is_full() is False
    assert open_sec.available_seats() == 7


# 5. Model Test: AcademicAdvisor Approve/Reject
def test_advisor_model_decisions():
    advisor = AcademicAdvisor("U2", "Dr. Mayada", "m@zc.edu", "123", "ADV-01", "CSAI")
    schedule = Schedule("SCH-TEST", "202400101", "Fall 2026", status="Pending")

    advisor.approveSchedule(schedule, "Great plan")
    assert schedule.status == "Approved"
    assert schedule.advisorComment == "Great plan"

    advisor.rejectSchedule(schedule, "Missing prerequisite")
    assert schedule.status == "Rejected"
    assert schedule.advisorComment == "Missing prerequisite"


# 6. Controller Route Test: GPA & Degree Audit View (FR-07)
def test_gpa_page_loads(client):
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = "USR-STU-01"
        sess["name"] = "Youssef Ahmed"
        sess["role"] = "Student"
        sess["studentId"] = "202400101"

    response = client.get("/gpa")
    assert response.status_code == 200
    assert b"GPA Calculator" in response.data
    assert b"Youssef Ahmed" in response.data


# 7. Controller API Test: What-If GPA Simulator (FR-06)
def test_gpa_simulator_api(client):
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = "USR-STU-01"
        sess["name"] = "Youssef Ahmed"
        sess["role"] = "Student"
        sess["studentId"] = "202400101"

    response = client.post(
        "/api/gpa/simulate",
        json={
            "student_id": "202400101",
            "planned_courses": [
                {"courseCode": "CSAI 203", "credits": 3, "grade": "A"}
            ],
        },
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["termGpa"] == 4.0
    assert data["termCredits"] == 3
    assert data["projectedTotalCredits"] > 3
    assert 0.0 <= data["projectedCgpa"] <= 4.0


# 8. Controller Route & API Test: Advisor Review (FR-11)
def test_advisor_review_workflow(client):
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = "USR-ADV-01"
        sess["name"] = "Dr. Mayada Mansour Ali"
        sess["role"] = "AcademicAdvisor"
        sess["advisorId"] = "ADV-01"

    page = client.get("/advisor")
    assert page.status_code == 200
    assert b"Dr. Mayada Mansour Ali" in page.data

    # Reject without comment must fail with 400
    bad_reject = client.post(
        "/api/advisor/review",
        json={"scheduleId": "SCH-2026-01", "action": "Rejected", "advisorComment": ""},
    )
    assert bad_reject.status_code == 400

    # Approve must succeed with 200
    good_approve = client.post(
        "/api/advisor/review",
        json={"scheduleId": "SCH-2026-01", "action": "Approved", "advisorComment": "Approved!"},
    )
    assert good_approve.status_code == 200
    assert good_approve.get_json()["status"] == "Approved"