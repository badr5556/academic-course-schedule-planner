"""
Flask Blueprint for Authentication & Landing routes (Bonus 1A).
"""

from flask import Blueprint, redirect, render_template, request, session, url_for
from src.controllers.track1_controller import AuthController

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    if session.get("user_id"):
        return AuthController.redirect_by_role()
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        two_fa_code = request.form.get("two_fa_code", "")
        ok, message = AuthController.authenticate(email, password, two_fa_code)
        if ok:
            return AuthController.redirect_by_role()
        error = message

    return render_template("login.html", error=error, email=email)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))