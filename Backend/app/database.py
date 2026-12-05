import os
import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

# Load environment variables from Backend/.env for local development.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
IS_LOCAL_DB = DB_HOST.lower() in {"localhost", "127.0.0.1", "::1"}

DB_CONFIG = {
    "host": DB_HOST,
    "port": DB_PORT,
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "credit_score_db"),
    "charset": "utf8mb4",
    "cursorclass": DictCursor,
    "connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "10")),
    "read_timeout": int(os.getenv("DB_READ_TIMEOUT", "30")),
    "write_timeout": int(os.getenv("DB_WRITE_TIMEOUT", "30")),
}

# TiDB Cloud public endpoints require TLS. Use the platform's trusted CA
# store and verify the server certificate and hostname.
if not IS_LOCAL_DB:
    DB_CONFIG.update({
        "ssl": {},
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    })


def get_db_connection():
    """Create a MySQL/TiDB connection; remote connections require verified TLS."""
    try:
        return pymysql.connect(**DB_CONFIG)
    except pymysql.MySQLError as error:
        # Do not print credentials or connection strings.
        print(f"Database connection error: {type(error).__name__}: {error}")
        return None
