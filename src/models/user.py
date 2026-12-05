class User:
    def __init__(self, userId: str, name: str, email: str, password: str, role: str):
        self.userId = userId
        self.name = name
        self.email = email
        self.password = password
        self.role = role

    def to_dict(self) -> dict:
        return {
            "userId": self.userId,
            "name": self.name,
            "email": self.email,
            "role": self.role,
        }


class Student(User):
    GRADE_POINTS = {
        "A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7,
        "C+": 2.3, "C": 2.0, "C-": 1.7, "D+": 1.3, "D": 1.0, "F": 0.0,
    }

    def __init__(
        self,
        userId: str,
        name: str,
        email: str,
        password: str,
        studentId: str,
        advisorId: str,
        major: str,
        semester: int = 1,
        gpa: float = 0.0,
        cgpa: float = 0.0,
        completedCredits: int = 0,
    ):
        super().__init__(userId, name, email, password, role="Student")
        self.studentId = studentId
        self.advisorId = advisorId
        self.major = major
        self.semester = semester
        self.gpa = gpa
        self.cgpa = cgpa
        self.completedCredits = completedCredits

    def calculateGPA(self, records: list) -> float:
        total_points = 0.0
        total_credits = 0
        for rec in records:
            grade = str(rec["grade"]).strip().upper()
            pts = self.GRADE_POINTS.get(grade)
            if pts is not None:
                credits = int(rec["credits"])
                total_points += pts * credits
                total_credits += credits
        self.gpa = round(total_points / total_credits, 2) if total_credits > 0 else 0.0
        return self.gpa

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "studentId": self.studentId,
            "advisorId": self.advisorId,
            "major": self.major,
            "semester": self.semester,
            "gpa": self.gpa,
            "cgpa": self.cgpa,
            "completedCredits": self.completedCredits,
        })
        return data


class AcademicAdvisor(User):
    def __init__(
        self,
        userId: str,
        name: str,
        email: str,
        password: str,
        advisorId: str,
        department: str,
    ):
        super().__init__(userId, name, email, password, role="AcademicAdvisor")
        self.advisorId = advisorId
        self.department = department

    def approveSchedule(self, schedule, comment: str = "Approved"):
        schedule.status = "Approved"
        schedule.advisorComment = comment

    def rejectSchedule(self, schedule, comment: str):
        schedule.status = "Rejected"
        schedule.advisorComment = comment


class SystemAdmin(User):
    def __init__(self, userId: str, name: str, email: str, password: str, adminId: str):
        super().__init__(userId, name, email, password, role="SystemAdmin")
        self.adminId = adminId