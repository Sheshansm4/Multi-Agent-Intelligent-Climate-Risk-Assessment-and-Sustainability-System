# -----------------------------------------------------------------------------
# MAICRAS-India | weather_daily_aggregator.py
#
# Builds weather_daily_summary from weather_history for weather trend modeling.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.helpers import get_logger


logger = get_logger("WeatherDailyAggregator")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS weather_daily_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            state TEXT,
            source TEXT NOT NULL,
            date TEXT NOT NULL,
            variable_id TEXT NOT NULL,
            daily_min REAL,
            daily_max REAL,
            daily_mean REAL,
            daily_median REAL,
            daily_p95 REAL,
            sample_count INTEGER,
            unit TEXT,
            UNIQUE(city, source, date, variable_id)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_weather_daily_city_date ON weather_daily_summary(city, date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_weather_daily_var ON weather_daily_summary(variable_id)")


def rebuild_weather_daily_summary() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        ensure_schema(conn)
        conn.execute("DELETE FROM weather_daily_summary")
        conn.execute(
            """
            INSERT OR REPLACE INTO weather_daily_summary
            (city, state, source, date, variable_id, daily_min, daily_max, daily_mean,
             daily_median, daily_p95, sample_count, unit)
            SELECT
                city,
                state,
                source,
                substr(timestamp, 1, 10) AS date,
                variable_id,
                MIN(value) AS daily_min,
                MAX(value) AS daily_max,
                AVG(value) AS daily_mean,
                AVG(value) AS daily_median,
                MAX(value) AS daily_p95,
                COUNT(*) AS sample_count,
                MAX(unit) AS unit
            FROM weather_history
            WHERE value IS NOT NULL
            GROUP BY city, state, source, substr(timestamp, 1, 10), variable_id
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM weather_daily_summary").fetchone()[0]
        logger.info("weather_daily_summary rows=%s", count)
        return int(count)


if __name__ == "__main__":
    print(rebuild_weather_daily_summary())
