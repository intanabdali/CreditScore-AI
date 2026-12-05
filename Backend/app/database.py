import os
import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

# Load environment variables from Backend/.env (local development).
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))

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

# TiDB Cloud public endpoints require TLS. Verify both the CA chain and
# hostname; never silently fall back to an unencrypted remote connection.
IS_LOCAL_DB = DB_HOST.lower() in {"localhost", "127.0.0.1", "::1"}

if not IS_LOCAL_DB:
    DB_SSL_CA = os.getenv("DB_SSL_CA")
    if not DB_SSL_CA:
        raise RuntimeError(
            "DB_SSL_CA must point to the TiDB Cloud CA certificate for remote databases."
        )
    if not os.path.isfile(DB_SSL_CA):
        raise RuntimeError("The configured DB_SSL_CA file does not exist.")

    DB_CONFIG.update({
        "ssl_ca": DB_SSL_CA,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    })


def get_db_connection():
    """Create a MySQL/TiDB connection, requiring verified TLS remotely."""
    try:
        return pymysql.connect(**DB_CONFIG)
    except pymysql.MySQLError as error:
        # Do not print credentials or connection strings.
        print(f"Database connection error: {type(error).__name__}: {error}")
        return None
