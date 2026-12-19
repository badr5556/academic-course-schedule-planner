from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, abort
from src.repositories.advisor_repository import AdvisorRepository
from src.repositories.student_repository import StudentRepository

advisor_bp = Blueprint("advisor", __name__)
advisor_repo = AdvisorRepository()
student_repo = StudentRepository()


def _get_advisor_id():
    # Return the logged-in advisor ID or block non-advisor users
    if not session.get("user_id"):
        return None
    if session.get("role") != "AcademicAdvisor":
        abort(403)
    return session.get("advisorId")


def _fetch_advisor_dashboard(advisor_id: str):
    # Load advisor profile and all advisee schedules via repositories
    advisor = advisor_repo.get_advisor_profile(advisor_id)
    if not advisor:
        return None

    schedule_rows = advisor_repo.get_advisee_schedules(advisor_id)
    schedules = []
    for row in schedule_rows:
        item = dict(row)

        # Attach selected sections and calculate unique total credits
        sections = advisor_repo.get_schedule_sections(item["scheduleId"])
        item["sections"] = [dict(sec) for sec in sections]

        unique_courses = {sec["courseCode"]: sec["credits"] for sec in item["sections"]}
        item["totalCredits"] = sum(unique_courses.values())

        # Attach the student's completed academic records
        records = student_repo.get_academic_records(item["studentId"], include_record_id=False)
        item["academicRecords"] = [dict(rec) for rec in records]

        schedules.append(item)

    return {"advisor": dict(advisor), "schedules": schedules}


@advisor_bp.route("/advisor", methods=["GET"])
def advisor_view():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    advisor_id = _get_advisor_id()
    if not advisor_id:
        abort(403)
    data = _fetch_advisor_dashboard(advisor_id)
    if not data:
        return "Advisor not found", 404
    return render_template("advisor_review.html", data=data)


@advisor_bp.route("/api/advisor/review", methods=["POST"])
def review_schedule():
    if not session.get("user_id"):
        return jsonify({"error": "Authentication required"}), 401
    if session.get("role") != "AcademicAdvisor":
        return jsonify({"error": "Forbidden"}), 403

    advisor_id = session.get("advisorId")
    if not advisor_id:
        return jsonify({"error": "Advisor profile not found in session"}), 403

    payload = request.get_json(silent=True) or {} if request.is_json else request.form

    schedule_id = payload.get("scheduleId")
    action = str(payload.get("action", "")).strip().capitalize()
    comment = str(payload.get("advisorComment", "")).strip()

    if action == "Approve":
        action = "Approved"
    elif action == "Reject":
        action = "Rejected"

    if not schedule_id or action not in ("Approved", "Rejected"):
        return jsonify({"error": "Invalid scheduleId or action (must be Approved or Rejected)."}), 400

    if action == "Rejected" and not comment:
        return jsonify({"error": "A feedback comment is required when rejecting a schedule."}), 400

    # Ensure the schedule belongs to one of this advisor's assigned students
    if not advisor_repo.is_schedule_assigned_to_advisor(schedule_id, advisor_id):
        return jsonify({"error": "Schedule not found or not assigned to this advisor."}), 404

    final_comment = comment if comment else "Approved by academic advisor."
    advisor_repo.update_schedule_review(schedule_id, action, final_comment)

    if request.is_json:
        return jsonify({
            "message": f"Schedule {schedule_id} marked as {action}.",
            "scheduleId": schedule_id,
            "status": action,
            "advisorComment": final_comment,
        }), 200

    return redirect(url_for("advisor.advisor_view"))