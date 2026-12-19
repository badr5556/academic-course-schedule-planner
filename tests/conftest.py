import pytest
from src.app import create_app
from src.database.db import DatabaseConnection
from src.database.seed import init_db


@pytest.fixture
def app(tmp_path):
    # Create a temporary database path so tests never touch real data
    db_file = tmp_path / "test_planner.db"

    # Save current DB path and reset the Singleton before starting the test
    original_db_path = DatabaseConnection().db_path
    DatabaseConnection.reset_instance()

    # Build a fresh Flask app in testing mode using the temp database
    test_app = create_app(
        config_name="testing",
        test_config={
            "DB_PATH": str(db_file),
            "TESTING": True,
        },
    )

    # Create tables and seed initial test data inside the temp database
    init_db()

    yield test_app

    # Restore the original DB path after the test finishes
    DatabaseConnection.reset_instance(db_path=original_db_path)


@pytest.fixture
def client(app):
    # Provide a Flask test client to send simulated HTTP requests
    return app.test_client()