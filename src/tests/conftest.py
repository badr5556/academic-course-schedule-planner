import os
import sys
import pytest

# Add project root to Python path so `src.*` imports work everywhere
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.app import create_app
from src.database.seed import init_db


@pytest.fixture(scope="module")
def client():
    """Initialize a fresh database and return a Flask test client."""
    init_db()
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client
    # Restore clean seed data after tests finish
    init_db()