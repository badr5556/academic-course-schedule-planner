class Schedule:
    def __init__(
        self,
        scheduleId: str,
        studentId: str,
        semester: str,
        status: str = "Draft",
        advisorComment: str = None,
        sections: list = None,
    ):
        self.scheduleId = scheduleId
        self.studentId = studentId
        self.semester = semester
        self.status = status
        self.advisorComment = advisorComment
        self.sections = sections or []

    def to_dict(self) -> dict:
        return {
            "scheduleId": self.scheduleId,
            "studentId": self.studentId,
            "semester": self.semester,
            "status": self.status,
            "advisorComment": self.advisorComment,
            "sections": [s.to_dict() if hasattr(s, "to_dict") else s for s in self.sections],
        }


class AcademicRecord:
    def __init__(
        self,
        recordId: str,
        studentId: str,
        courseCode: str,
        grade: str,
        semester: str,
        credits: int = 0,
    ):
        self.recordId = recordId
        self.studentId = studentId
        self.courseCode = courseCode
        self.grade = grade
        self.semester = semester
        self.credits = credits

    def to_dict(self) -> dict:
        return {
            "recordId": self.recordId,
            "studentId": self.studentId,
            "courseCode": self.courseCode,
            "grade": self.grade,
            "semester": self.semester,
            "credits": self.credits,
        }


class WaitlistEntry:
    def __init__(
        self,
        entryId: str,
        studentId: str,
        sectionId: str,
        priorityScore: float,
        timestamp: str,
        status: str = "Waiting",
    ):
        self.entryId = entryId
        self.studentId = studentId
        self.sectionId = sectionId
        self.priorityScore = priorityScore
        self.timestamp = timestamp
        self.status = status

    def to_dict(self) -> dict:
        return {
            "entryId": self.entryId,
            "studentId": self.studentId,
            "sectionId": self.sectionId,
            "priorityScore": self.priorityScore,
            "timestamp": self.timestamp,
            "status": self.status,
        }