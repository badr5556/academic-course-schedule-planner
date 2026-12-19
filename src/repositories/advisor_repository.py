from src.repositories.base_repository import BaseRepository


class AdvisorRepository(BaseRepository):
    """Data access layer for academic advisors and advisee schedule reviews."""

    def get_advisor_profile(self, advisor_id):
        # Fetch advisor profile joined with user name and email
        return self.fetch_one(
            """
            SELECT a.advisorId, a.department, u.name, u.email
            FROM ACADEMIC_ADVISORS a
            JOIN USERS u ON a.userId = u.userId
            WHERE a.advisorId = ?
            """,
            (advisor_id,),
        )

    def get_advisee_schedules(self, advisor_id):
        # Fetch schedules of all students assigned to this advisor (Pending first)
        return self.fetch_all(
            """
            SELECT sc.scheduleId, sc.studentId, sc.semester, sc.status, sc.advisorComment,
                   u.name AS studentName, s.major, s.semester AS studentSemester,
                   s.gpa, s.cgpa, s.completedCredits
            FROM SCHEDULES sc
            JOIN STUDENTS s ON sc.studentId = s.studentId
            JOIN USERS u ON s.userId = u.userId
            WHERE s.advisorId = ?
            ORDER BY CASE sc.status WHEN 'Pending' THEN 0 ELSE 1 END, sc.scheduleId
            """,
            (advisor_id,),
        )

    def get_schedule_sections(self, schedule_id):
        # Fetch all sections attached to a specific student schedule
        return self.fetch_all(
            """
            SELECT cs.sectionId, cs.courseCode, c.courseName, c.credits,
                   cs.days, cs.timeSlot, cs.room, cs.instructor
            FROM SCHEDULE_SECTIONS ss
            JOIN COURSE_SECTIONS cs ON ss.sectionId = cs.sectionId
            JOIN COURSES c ON cs.courseCode = c.courseCode
            WHERE ss.scheduleId = ?
            ORDER BY cs.courseCode, cs.sectionId
            """,
            (schedule_id,),
        )

    def is_schedule_assigned_to_advisor(self, schedule_id, advisor_id):
        # Verify that the given schedule belongs to one of this advisor's students
        row = self.fetch_one(
            """
            SELECT sc.scheduleId
            FROM SCHEDULES sc
            JOIN STUDENTS s ON sc.studentId = s.studentId
            WHERE sc.scheduleId = ? AND s.advisorId = ?
            """,
            (schedule_id, advisor_id),
        )
        return row is not None

    def update_schedule_review(self, schedule_id, status, advisor_comment):
        # Save the advisor's approval/rejection decision and feedback comment
        return self.execute(
            "UPDATE SCHEDULES SET status = ?, advisorComment = ? WHERE scheduleId = ?",
            (status, advisor_comment, schedule_id),
        )