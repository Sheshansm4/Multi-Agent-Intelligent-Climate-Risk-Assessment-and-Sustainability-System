# -----------------------------------------------------------------------------
# MAICRAS-India | air_daily_aggregator.py
#
# Builds ML-ready daily AQI summaries from raw hourly/source air_history rows.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.helpers import calculate_aqi, get_logger


logger = get_logger("AirDailyAggregator")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

AQ_POLLUTANTS = [
    "pm2_5",
    "pm10",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "carbon_monoxide",
    "ammonia",
]


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS air_daily_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            state TEXT,
            source TEXT NOT NULL,
            date TEXT NOT NULL,
            pollutant_id TEXT NOT NULL,
            daily_min REAL,
            daily_max REAL,
            daily_mean REAL,
            daily_median REAL,
            daily_p95 REAL,
            sample_count INTEGER,
            unit TEXT,
            UNIQUE(city, source, date, pollutant_id)
        )
        """
    )


def _p95(series: pd.Series) -> float:
    return float(series.quantile(0.95))


def build_daily_summary() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        init_db(conn)
        air = pd.read_sql_query(
            """
            SELECT city, state, station AS source, substr(last_update, 1, 10) AS date,
                   pollutant_id, avg_value, unit
            FROM air_history
            WHERE avg_value IS NOT NULL
              AND pollutant_id IN ({})
            """.format(",".join("?" for _ in AQ_POLLUTANTS)),
            conn,
            params=AQ_POLLUTANTS,
        )

        if air.empty:
            logger.warning("No air_history rows available for daily aggregation")
            return 0

        grouped = (
            air.groupby(["city", "state", "source", "date", "pollutant_id", "unit"], dropna=False)["avg_value"]
            .agg(
                daily_min="min",
                daily_max="max",
                daily_mean="mean",
                daily_median="median",
                daily_p95=_p95,
                sample_count="count",
            )
            .reset_index()
        )

        rows = [
            (
                r.city,
                r.state,
                r.source,
                r.date,
                r.pollutant_id,
                round(float(r.daily_min), 4),
                round(float(r.daily_max), 4),
                round(float(r.daily_mean), 4),
                round(float(r.daily_median), 4),
                round(float(r.daily_p95), 4),
                int(r.sample_count),
                r.unit,
            )
            for r in grouped.itertuples(index=False)
        ]

        pivot = grouped.pivot_table(
            index=["city", "state", "source", "date"],
            columns="pollutant_id",
            values="daily_mean",
            aggfunc="first",
        ).reset_index()

        for r in pivot.itertuples(index=False):
            pollutant_values = {
                p: getattr(r, p)
                for p in AQ_POLLUTANTS
                if hasattr(r, p) and pd.notna(getattr(r, p))
            }
            if not pollutant_values:
                continue
            aqi = calculate_aqi(pollutant_values).get("aqi")
            if aqi is None:
                continue
            rows.append(
                (
                    r.city,
                    r.state,
                    r.source,
                    r.date,
                    "composite_aqi",
                    float(aqi),
                    float(aqi),
                    float(aqi),
                    float(aqi),
                    float(aqi),
                    1,
                    "score",
                )
            )

        cur = conn.cursor()
        cur.execute("DELETE FROM air_daily_summary")
        cur.executemany(
            """
            INSERT OR REPLACE INTO air_daily_summary
            (city, state, source, date, pollutant_id, daily_min, daily_max,
             daily_mean, daily_median, daily_p95, sample_count, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        logger.info(f"Built {len(rows)} air_daily_summary rows")
        return len(rows)


if __name__ == "__main__":
    count = build_daily_summary()
    print(f"air_daily_summary rows: {count}")
