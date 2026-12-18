import os
from pathlib import Path
import pyodbc
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def _load_env() -> None:
    """Loads KEY=VALUE pairs from the project root .env file."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def detect_sql_driver() -> str:
    """Selects the best installed SQL Server ODBC driver."""
    preferred = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server Native Client 11.0",
        "SQL Server",
    ]
    installed = pyodbc.drivers()
    for driver in preferred:
        if driver in installed:
            return driver
    raise RuntimeError(f"No compatible SQL Server ODBC driver found. Installed: {installed}")


def build_connection_string() -> str:
    _load_env()
    server = os.getenv("DB_SERVER", r".\SQLEXPRESS")
    database = os.getenv("DB_NAME", "SmartInventory")
    driver = detect_sql_driver()

    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
    )
    if "ODBC Driver" in driver:
        conn_str += "TrustServerCertificate=yes;"
    return conn_str


def get_engine():
    """Returns a SQLAlchemy engine for pandas read_sql queries."""
    conn_str = build_connection_string()
    connection_url = URL.create("mssql+pyodbc", query={"odbc_connect": conn_str})
    return create_engine(connection_url)


def get_pyodbc_connection() -> pyodbc.Connection:
    """Returns a raw pyodbc connection for transactional stored procedures."""
    return pyodbc.connect(build_connection_string(), autocommit=False)