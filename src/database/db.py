import sqlite3
import os

# Build the default path to academic_planner.db inside src/database/
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "academic_planner.db")

# Active database path (can be switched for testing or other environments)
DB_PATH = DEFAULT_DB_PATH


class DatabaseConnection:
    """Singleton connection manager for the SQLite database."""
    _instance = None

    def __new__(cls):
        # Create only one instance of this class and reuse it
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    @property
    def db_path(self):
        # Return the current database file path
        return DB_PATH

    @db_path.setter
    def db_path(self, value):
        # Update the global database path (kept as string)
        global DB_PATH
        DB_PATH = str(value)

    @classmethod
    def configure(cls, db_path):
        # Switch the database path and reset the Singleton if the path changed
        global DB_PATH
        path_str = str(db_path)
        if DB_PATH != path_str:
            DB_PATH = path_str
            cls._instance = None

    @classmethod
    def reset_instance(cls, db_path=None):
        # Clear the Singleton instance (and optionally change DB path) for clean tests
        global DB_PATH
        cls._instance = None
        if db_path is not None:
            DB_PATH = str(db_path)

    def get_connection(self):
        # Open a new SQLite connection, return rows as dict-like objects, and enforce foreign keys
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn


def get_db_connection():
    # Helper kept so existing modules can keep importing get_db_connection
    return DatabaseConnection().get_connection()