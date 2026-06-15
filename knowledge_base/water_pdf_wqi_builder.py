# -----------------------------------------------------------------------------
# MAICRAS-India | water_pdf_wqi_builder.py
#
# Builds WQI scores from real CPCB/NWMP PDF-extracted observations.
# This table is for grounded display/coverage; annual PDF rows are usually too
# sparse for daily ML forecasting.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.helpers import calculate_wqi, get_logger


logger = get_logger("WaterPDFWQIBuilder")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

WQI_PARAMETERS = [
    "do",
    "bod",
    "fecal_coliforms",
    "ph",
    "nitrate",
    "tds",
    "chromium",
    "arsenic",
    "fluoride",
    "total_nitrogen",
    "cadmium",
]


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS water_pdf_wqi_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            state TEXT,
            river TEXT,
            observation_year INTEGER NOT NULL,
            observation_date TEXT,
            wqi_score REAL NOT NULL,
            wqi_category TEXT,
            primary_pollutant TEXT,
            parameter_count INTEGER,
            source_pdf_count INTEGER,
            station_count INTEGER,
            data_quality TEXT NOT NULL,
            citation TEXT,
            UNIQUE(city, observation_year)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_water_pdf_wqi_city_year ON water_pdf_wqi_summary(city, observation_year)")


def build_pdf_wqi_summary() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        ensure_schema(conn)
        df = pd.read_sql_query(
            """
            SELECT city, state, river, observation_year, observation_date, source_pdf,
                   station_code, parameter, value, citation
            FROM water_pdf_observations
            WHERE validation_status = 'valid'
              AND parameter IN ({})
            """.format(",".join("?" for _ in WQI_PARAMETERS)),
            conn,
            params=WQI_PARAMETERS,
        )
        if df.empty:
            logger.warning("No valid PDF water observations available")
            return 0

        rows = []
        for (city, year), group in df.groupby(["city", "observation_year"], dropna=False):
            params = group.groupby("parameter")["value"].mean().to_dict()
            result = calculate_wqi(params)
            wqi = result.get("wqi")
            if wqi is None:
                continue
            sub_scores = result.get("sub_scores", {})
            primary = max(sub_scores, key=sub_scores.get) if sub_scores else None
            rows.append(
                (
                    city,
                    group["state"].dropna().iloc[0] if group["state"].notna().any() else "",
                    group["river"].dropna().iloc[0] if group["river"].notna().any() else "",
                    int(year),
                    f"{int(year)}-06-01",
                    float(wqi),
                    result.get("category"),
                    primary,
                    int(len(params)),
                    int(group["source_pdf"].nunique()),
                    int(group["station_code"].nunique()),
                    "official_pdf_annual_parameter_wqi",
                    "; ".join(sorted(set(group["source_pdf"].dropna().astype(str))))[:1000],
                )
            )

        conn.execute("DELETE FROM water_pdf_wqi_summary")
        conn.executemany(
            """
            INSERT OR REPLACE INTO water_pdf_wqi_summary
            (city, state, river, observation_year, observation_date, wqi_score,
             wqi_category, primary_pollutant, parameter_count, source_pdf_count,
             station_count, data_quality, citation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        logger.info("Built water_pdf_wqi_summary rows=%s", len(rows))
        return len(rows)


if __name__ == "__main__":
    print(build_pdf_wqi_summary())
