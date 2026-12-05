from flask import Flask, redirect, url_for
from src.controllers.gpa_controller import gpa_bp
from src.controllers.advisor_controller import advisor_bp


def create_app():
    app = Flask(__name__)
    app.secret_key = "csai203-academic-planner-secret-key"

    # Track 3 (Youssef)
    app.register_blueprint(gpa_bp)
    app.register_blueprint(advisor_bp)

    # Track 1 (Badr) - uncomment after merge:
    # from src.controllers.auth_controller import auth_bp
    # from src.controllers.catalog_controller import catalog_bp
    # from src.controllers.admin_controller import admin_bp
    # app.register_blueprint(auth_bp)
    # app.register_blueprint(catalog_bp)
    # app.register_blueprint(admin_bp)

    # Track 2 (Ziad) - uncomment after merge:
    # from src.controllers.schedule_controller import schedule_bp
    # app.register_blueprint(schedule_bp)

    @app.route("/")
    def index():
        return redirect(url_for("gpa.gpa_view"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)