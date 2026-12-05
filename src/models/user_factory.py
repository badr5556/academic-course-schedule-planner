from src.models.user import User, Student, AcademicAdvisor, SystemAdmin


class UserFactory:
    @staticmethod
    def create_user(role: str, **kwargs) -> User:
        if role == "Student":
            return Student(**kwargs)
        if role == "AcademicAdvisor":
            return AcademicAdvisor(**kwargs)
        if role == "SystemAdmin":
            return SystemAdmin(**kwargs)
        raise ValueError(f"Unknown user role: {role}")