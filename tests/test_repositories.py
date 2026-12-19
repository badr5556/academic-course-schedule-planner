from src.repositories import (
    CourseRepository,
    StudentRepository,
    AdvisorRepository,
    AnalyticsRepository,
)


def test_course_repository_crud(app):
    # Verify course and section CRUD operations on an isolated test DB
    repo = CourseRepository()
    initial_courses = repo.get_all_courses()
    assert len(initial_courses) > 0

    assert repo.course_exists("REPO 999") is False
    repo.add_course("REPO 999", "Repository Pattern Lab", 3)
    assert repo.course_exists("REPO 999") is True
    assert repo.is_course_in_academic_records("REPO 999") is False

    assert repo.section_exists("SEC-REPO-1") is False
    repo.add_section("SEC-REPO-1", "REPO 999", "Sun/Tue", "08:00-09:15", "Z-901", "Dr. Repo", 25)
    assert repo.section_exists("SEC-REPO-1") is True
    assert len(repo.get_sections_for_conflict_check()) == len(repo.get_all_sections())

    assert repo.delete_section("SEC-REPO-1") == 1
    assert repo.section_exists("SEC-REPO-1") is False

    assert repo.delete_course("REPO 999") == 1
    assert repo.course_exists("REPO 999") is False


def test_student_repository_queries(app):
    # Verify student profile and academic records queries
    repo = StudentRepository()
    assert repo.get_student_with_user("NON_EXISTENT_ID") is None

    # Fetch an existing studentId from the seeded database via BaseRepository
    first_student = repo.fetch_one("SELECT studentId FROM STUDENTS LIMIT 1")
    assert first_student is not None

    profile = repo.get_student_with_user(first_student["studentId"])
    assert profile is not None
    assert profile["studentId"] == first_student["studentId"]
    assert "name" in profile.keys()

    records_with_id = repo.get_academic_records(first_student["studentId"], include_record_id=True)
    records_no_id = repo.get_academic_records(first_student["studentId"], include_record_id=False)
    assert len(records_with_id) == len(records_no_id)


def test_advisor_repository_queries_and_review(app):
    # Verify advisor profile, advisee schedules, and review status update
    repo = AdvisorRepository()
    first_advisor = repo.fetch_one("SELECT advisorId FROM ACADEMIC_ADVISORS LIMIT 1")
    assert first_advisor is not None
    advisor_id = first_advisor["advisorId"]

    profile = repo.get_advisor_profile(advisor_id)
    assert profile is not None
    assert profile["advisorId"] == advisor_id

    schedules = repo.get_advisee_schedules(advisor_id)
    assert isinstance(schedules, list)
    if schedules:
        sched_id = schedules[0]["scheduleId"]
        assert repo.is_schedule_assigned_to_advisor(sched_id, advisor_id) is True
        sections = repo.get_schedule_sections(sched_id)
        assert isinstance(sections, list)

        updated = repo.update_schedule_review(sched_id, "Approved", "Looks good.")
        assert updated == 1


def test_analytics_repository_aggregations(app):
    # Verify all analytics aggregation queries return valid results
    repo = AnalyticsRepository()
    assert repo.get_courses_count() > 0

    sec_stats = repo.get_sections_stats()
    assert sec_stats["cnt"] > 0

    stu_stats = repo.get_students_stats()
    assert stu_stats["cnt"] > 0

    assert repo.get_active_waitlist_count() >= 0
    assert isinstance(repo.get_schedule_status_counts(), list)
    assert isinstance(repo.get_top_courses(limit=5), list)
    assert isinstance(repo.get_waitlist_hotspots(limit=5), list)
    assert isinstance(repo.get_students_by_major(), list)
    assert isinstance(repo.get_near_full_sections(threshold=0.8), list)