import os
from pathlib import Path

# Base folder of the project (where config.py lives)
BASE_DIR = Path(__file__).resolve().parent


class Config:
    # Default secret key for Flask sessions (uses environment variable if set)
    SECRET_KEY = os.environ.get("SECRET_KEY", "csai203-academic-planner-secret-key")

    # Default path to the SQLite database file
    DB_PATH = os.environ.get(
        "DB_PATH",
        str(BASE_DIR / "src" / "database" / "academic_planner.db"),
    )

    # Safe defaults for all environments
    DEBUG = False
    TESTING = False

    # Basic cookie security settings
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class DevelopmentConfig(Config):
    # Enable debug mode for local development
    DEBUG = True


class TestingConfig(Config):
    # Enable testing mode with an isolated secret key and test database
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key"

    # Use a real file instead of ":memory:" because get_connection() opens a new connection each time
    DB_PATH = str(BASE_DIR / "test_academic_planner.db")


class ProductionConfig(Config):
    # Strict production mode; SECRET_KEY must come from the environment
    DEBUG = False
    TESTING = False
    SECRET_KEY = os.environ.get("SECRET_KEY")


# Map environment names to their config classes
config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}


def get_config(config_name=None):
    # Pick config from argument, FLASK_ENV variable, or fall back to "default"
    env_name = (config_name or os.environ.get("FLASK_ENV", "default")).lower()
    if env_name not in config_by_name:
        raise ValueError(f"Unknown config name: {env_name}")
    return config_by_name[env_name]