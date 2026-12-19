from src.app import create_app
from src.models.workflow_strategies import (
    AdvisorWorkloadBalancer,
    ClosedSectionOverrideStrategy,
    CreditOverloadStrategy,
    ExceptionEvaluator,
    PrerequisiteWaiverStrategy,
    StudentCountWorkloadStrategy,
    WeightedWorkloadStrategy,
)


def test_blueprints_registered():
    app = create_app()
    for bp_name in ("auth", "catalog", "admin", "workflows"):
        assert bp_name in app.blueprints


def test_credit_overload_strategy_thresholds():
    evaluator = ExceptionEvaluator.for_request_type("CreditOverload")
    assert isinstance(evaluator._strategy, CreditOverloadStrategy)

    high_gpa = evaluator.evaluate({"cgpa": 3.70}, {"requested_credits": 24})
    assert high_gpa["eligible"] is True
    assert high_gpa["auto_recommended"] is True

    low_gpa = evaluator.evaluate({"cgpa": 2.40}, {"requested_credits": 21})
    assert low_gpa["eligible"] is False


def test_prerequisite_waiver_and_override_strategies():
    waiver = ExceptionEvaluator.for_request_type("PrerequisiteWaiver")
    assert isinstance(waiver._strategy, PrerequisiteWaiverStrategy)
    res_waiver = waiver.evaluate(
        {"cgpa": 3.10, "completedCredits": 45},
        {"course_code": "CS301", "missing_prereqs": ["CS201"]},
    )
    assert res_waiver["eligible"] is True

    override = ExceptionEvaluator.for_request_type("ClosedSectionOverride")
    assert isinstance(override._strategy, ClosedSectionOverrideStrategy)
    res_override = override.evaluate(
        {"semester": 7, "completedCredits": 100},
        {"course_code": "CS401"},
    )
    assert res_override["eligible"] is True


def test_workload_balancer_switches_strategies():
    advisors = [
        {"advisorId": "ADV-1", "student_count": 10, "pending_schedules": 8, "pending_exceptions": 5},
        {"advisorId": "ADV-2", "student_count": 11, "pending_schedules": 0, "pending_exceptions": 0},
    ]
    count_balancer = AdvisorWorkloadBalancer(StudentCountWorkloadStrategy())
    assert count_balancer.recommend_advisor(advisors)["advisorId"] == "ADV-1"

    weighted_balancer = AdvisorWorkloadBalancer(WeightedWorkloadStrategy())
    assert weighted_balancer.recommend_advisor(advisors)["advisorId"] == "ADV-2"


def test_exceptions_and_workload_routes_require_auth():
    app = create_app()
    client = app.test_client()

    assert client.get("/exceptions").status_code == 302
    assert client.get("/admin/advisors/workload").status_code == 302
    assert client.get("/api/exceptions").status_code == 401
    assert client.get("/api/advisors/workload").status_code == 401