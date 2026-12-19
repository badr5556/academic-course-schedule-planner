from src.repositories.base_repository import BaseRepository


class StudentRepository(BaseRepository):
    """Data access layer for student profiles and academic records."""

    def get_student_with_user(self, student_id):
        # Fetch student profile joined with basic user account details
        return self.fetch_one(
            """
            SELECT s.*, u.name, u.email
            FROM STUDENTS s
            JOIN USERS u ON s.userId = u.userId
            WHERE s.studentId = ?
            """,
            (student_id,),
        )

    def get_academic_records(self, student_id, include_record_id=True):
        # Fetch completed course grades for a student ordered by semester and course
        if include_record_id:
            query = """
                SELECT ar.recordId, ar.courseCode, c.courseName, c.credits, ar.grade, ar.semester
                FROM ACADEMIC_RECORDS ar
                JOIN COURSES c ON ar.courseCode = c.courseCode
                WHERE ar.studentId = ?
                ORDER BY ar.semester, ar.courseCode
            """
        else:
            query = """
                SELECT ar.courseCode, c.courseName, c.credits, ar.grade, ar.semester
                FROM ACADEMIC_RECORDS ar
                JOIN COURSES c ON ar.courseCode = c.courseCode
                WHERE ar.studentId = ?
                ORDER BY ar.semester, ar.courseCode
            """
        return self.fetch_all(query, (student_id,))