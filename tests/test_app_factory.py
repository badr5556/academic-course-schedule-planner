import pytest
from src.app import create_app
from src.database.db import DatabaseConnection


def test_development_config():
    # Ensure development mode turns DEBUG on and keeps TESTING off
    original_db_path = DatabaseConnection().db_path
    try:
        app = create_app("development")
        assert app.config["DEBUG"] is True
        assert app.config["TESTING"] is False
    finally:
        # Always restore the original DB path
        DatabaseConnection.reset_instance(db_path=original_db_path)


def test_testing_config_isolated_db(app):
    # Confirm the app fixture uses testing mode and points to the temp database
    assert app.config["TESTING"] is True
    assert app.config["DEBUG"] is False
    assert app.config["DB_PATH"].endswith("test_planner.db")
    assert DatabaseConnection().db_path == app.config["DB_PATH"]


def test_production_config_requires_secret_key(monkeypatch):
    # Production must raise an error if SECRET_KEY is missing
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValueError):
        create_app("production")


def test_production_config_with_secret_key(monkeypatch):
    # Production works when SECRET_KEY is provided, with DEBUG and TESTING off
    original_db_path = DatabaseConnection().db_path
    monkeypatch.setenv("SECRET_KEY", "prod-test-secret")
    try:
        app = create_app("production")
        assert app.config["DEBUG"] is False
        assert app.config["TESTING"] is False
        assert app.config["SECRET_KEY"] == "prod-test-secret"
    finally:
        DatabaseConnection.reset_instance(db_path=original_db_path)


def test_invalid_config_name_raises():
    # Unknown environment names should raise a ValueError
    with pytest.raises(ValueError):
        create_app("unknown_env")