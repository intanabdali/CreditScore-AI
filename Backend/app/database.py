
import os
import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

# Load environment variables from Backend/.env
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "credit_score_db"),
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}


def get_db_connection():
    """Create and return a MySQL database connection."""
    try:
        connection = pymysql.connect(**DB_CONFIG)
        return connection

    except pymysql.MySQLError as error:
        print(f"Database connection error: {error}")
        return None
