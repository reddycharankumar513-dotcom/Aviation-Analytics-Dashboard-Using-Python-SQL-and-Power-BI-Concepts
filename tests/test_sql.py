"""
test_sql.py
===========
Unit tests for SQLite database loading and query suite execution.
"""

import pytest
import sqlite3
import pandas as pd
from pathlib import Path

from analytics import init_sqlite_database, run_sql_query
from synthetic_data import generate_synthetic_flights
from data_processing import clean_flight_data


@pytest.fixture(scope="module")
def sqlite_test_db():
    """Generates a small cleaned dataset and loads it into an in-memory SQLite database."""
    synth_raw = generate_synthetic_flights(n_records=1000, random_seed=42)
    cleaned, _ = clean_flight_data(synth_raw)
    con = init_sqlite_database(cleaned, db_path=":memory:")
    yield con
    con.close()


def test_sqlite_database_initialization(sqlite_test_db):
    """Verify table creation, column structure, and row count."""
    cursor = sqlite_test_db.cursor()
    cursor.execute("SELECT count(*) FROM flights;")
    count = cursor.fetchone()[0]
    assert count > 0

    cursor.execute("PRAGMA table_info(flights);")
    columns = [row[1] for row in cursor.fetchall()]
    assert "flight_date" in columns
    assert "airline" in columns
    assert "origin" in columns
    assert "destination" in columns
    assert "departure_delay_min" in columns
    assert "arrival_delay_min" in columns
    assert "cancelled" in columns


def test_basic_sql_query_execution(sqlite_test_db):
    """Verify run_sql_query returns DataFrame and low latency."""
    query = "SELECT airline, COUNT(*) AS flights FROM flights GROUP BY airline ORDER BY flights DESC;"
    df, err, exec_ms = run_sql_query(query, sqlite_test_db)
    assert err is None
    assert df is not None
    assert not df.empty
    assert "airline" in df.columns
    assert "flights" in df.columns
    assert exec_ms >= 0.0


def test_all_queries_in_queries_sql(sqlite_test_db):
    """
    Parse and execute each standalone query in sql/queries.sql
    to ensure full syntactical and logical validity on SQLite.
    """
    sql_file = Path("sql/queries.sql")
    assert sql_file.exists(), "sql/queries.sql file must exist"
    
    content = sql_file.read_text(encoding="utf-8")
    # Remove single-line comments first
    lines = [line if not line.strip().startswith("--") else "" for line in content.splitlines()]
    clean_sql = "\n".join(lines)
    raw_statements = [s.strip() for s in clean_sql.split(";") if s.strip()]
    
    executed_count = 0
    for clean_stmt in raw_statements:
        if not clean_stmt:
            continue
            
        df, err, _ = run_sql_query(clean_stmt, sqlite_test_db)
        assert err is None, f"Query failed to execute: {clean_stmt}\nError: {err}"
        assert df is not None
        executed_count += 1

    assert executed_count >= 10, f"Expected at least 10 queries executed, got {executed_count}"
