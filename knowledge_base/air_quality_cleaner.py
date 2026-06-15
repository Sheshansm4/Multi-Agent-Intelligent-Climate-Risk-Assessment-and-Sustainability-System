# -----------------------------------------------------------------------------
# MAICRAS-India | air_quality_cleaner.py
#
# Builds a clean, auditable daily air-quality table for ML/dashboard use.
# Raw API-derived rows in air_daily_summary remain untouched.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.helpers import AQI_BREAKPOINTS, calculate_aqi, get_logger


logger = get_logger("AirQualityCleaner")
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

POLLUTANT_TO_AQI_KEY = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
    "carbon_monoxide": "co",
    "ammonia": "nh3",
}

# CPCB National AQI breakpoint maxima. CO is stored by our ingestors in ug/m3,
# while CPCB CO breakpoints are mg/m3, so 50 mg/m3 becomes 50,000 ug/m3.
CPCB_DOMAIN_CAPS = {
    pollutant: (AQI_BREAKPOINTS[aqi_key][-1][1] * 1000 if pollutant == "carbon_monoxide" else AQI_BREAKPOINTS[aqi_key][-1][1])
    for pollutant, aqi_key in POLLUTANT_TO_AQI_KEY.items()
}
# Project ML/dashboard policy: keep raw API values untouched, but cap cleaned
# PM10 at the CPCB AQI score ceiling requested for severe-range stability.
CPCB_DOMAIN_CAPS["pm10"] = 500.0
CPCB_DOMAIN_CAPS["composite_aqi"] = 500.0

GROUNDING_CITATION = (
    "CPCB National Air Quality Index breakpoint maxima; "
    "robust Hampel/MAD seasonal outlier screening"
)


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS air_daily_clean (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            state TEXT,
            source TEXT NOT NULL,
            date TEXT NOT NULL,
            pollutant_id TEXT NOT NULL,
            raw_daily_min REAL,
            raw_daily_max REAL,
            raw_daily_mean REAL,
            raw_daily_median REAL,
            raw_daily_p95 REAL,
            clean_daily_min REAL,
            clean_daily_max REAL,
            clean_daily_mean REAL,
            clean_daily_median REAL,
            clean_daily_p95 REAL,
            sample_count INTEGER,
            unit TEXT,
            domain_cap REAL,
            cpcb_cap_applied INTEGER DEFAULT 0,
            robust_outlier_flag INTEGER DEFAULT 0,
            robust_upper_bound REAL,
            cleaning_method TEXT,
            source_table TEXT DEFAULT 'air_daily_summary',
            citation TEXT,
            UNIQUE(city, source, date, pollutant_id)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_air_daily_clean_city_date ON air_daily_clean(city, date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_air_daily_clean_pollutant ON air_daily_clean(pollutant_id)")


def _load_daily_summary(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT city, state, source, date, pollutant_id, daily_min, daily_max,
               daily_mean, daily_median, daily_p95, sample_count, unit
        FROM air_daily_summary
        WHERE pollutant_id IN ({})
        """.format(",".join("?" for _ in [*AQ_POLLUTANTS, "composite_aqi"])),
        conn,
        params=[*AQ_POLLUTANTS, "composite_aqi"],
    )


def _robust_upper_bounds(df: pd.DataFrame) -> pd.Series:
    bounds = pd.Series(index=df.index, dtype="float64")
    work = df[df["pollutant_id"].isin(["pm2_5", "pm10"])].copy()
    if work.empty:
        return bounds

    work["month"] = pd.to_datetime(work["date"]).dt.month

    def assign(group: pd.DataFrame) -> None:
        nonlocal bounds
        values = group["domain_capped_mean"].astype(float)
        median = float(values.median())
        mad = float((values - median).abs().median())
        if mad > 0:
            upper = median + (6.0 * 1.4826 * mad)
        else:
            upper = float(values.quantile(0.995))
        cap = float(group["domain_cap"].iloc[0])
        upper = max(0.0, min(cap, upper))
        bounds.loc[group.index] = upper

    grouped = work.groupby(["city", "source", "pollutant_id", "month"], dropna=False)
    grouped.apply(assign, include_groups=False)

    missing = bounds.loc[work.index].isna()
    if missing.any():
        fallback = work[missing].groupby(["city", "source", "pollutant_id"], dropna=False)
        fallback.apply(assign, include_groups=False)

    return bounds


def _clip_series(series: pd.Series, cap: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric.clip(lower=0).combine(cap, min)


def build_clean_air_daily_table() -> dict[str, int]:
    with sqlite3.connect(DB_PATH) as conn:
        ensure_schema(conn)
        df = _load_daily_summary(conn)
        if df.empty:
            logger.warning("air_daily_summary has no rows to clean")
            return {"rows": 0}

        df["domain_cap"] = df["pollutant_id"].map(CPCB_DOMAIN_CAPS).astype(float)
        for col in ["daily_min", "daily_max", "daily_mean", "daily_median", "daily_p95"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df["domain_capped_mean"] = _clip_series(df["daily_mean"], df["domain_cap"])
        df["robust_upper_bound"] = _robust_upper_bounds(df)
        df["robust_upper_bound"] = df["robust_upper_bound"].fillna(df["domain_cap"])

        df["cpcb_cap_applied"] = (
            (df["daily_min"] > df["domain_cap"])
            | (df["daily_max"] > df["domain_cap"])
            | (df["daily_mean"] > df["domain_cap"])
            | (df["daily_median"] > df["domain_cap"])
            | (df["daily_p95"] > df["domain_cap"])
            | (df["daily_min"] < 0)
            | (df["daily_max"] < 0)
            | (df["daily_mean"] < 0)
            | (df["daily_median"] < 0)
            | (df["daily_p95"] < 0)
        ).astype(int)

        df["robust_outlier_flag"] = (
            df["pollutant_id"].isin(["pm2_5", "pm10"])
            & (df["domain_capped_mean"] > df["robust_upper_bound"])
        ).astype(int)

        for src, dst in [
            ("daily_min", "clean_daily_min"),
            ("daily_max", "clean_daily_max"),
            ("daily_mean", "clean_daily_mean"),
            ("daily_median", "clean_daily_median"),
            ("daily_p95", "clean_daily_p95"),
        ]:
            domain_capped = _clip_series(df[src], df["domain_cap"])
            robust_capped = domain_capped.combine(df["robust_upper_bound"], min)
            df[dst] = domain_capped.where(~df["pollutant_id"].isin(["pm2_5", "pm10"]), robust_capped)

        df["cleaning_method"] = "none"
        df.loc[df["cpcb_cap_applied"].eq(1), "cleaning_method"] = "cpcb_domain_cap"
        df.loc[df["robust_outlier_flag"].eq(1), "cleaning_method"] = "robust_hampel_mad_winsorization"
        df.loc[df["cpcb_cap_applied"].eq(1) & df["robust_outlier_flag"].eq(1), "cleaning_method"] = (
            "cpcb_domain_cap + robust_hampel_mad_winsorization"
        )

        pollutant_rows = df[df["pollutant_id"].isin(AQ_POLLUTANTS)].copy()
        composite_rows = _recompute_clean_composite_aqi(pollutant_rows)
        cleaned = pd.concat([pollutant_rows, composite_rows], ignore_index=True)

        rows = [
            (
                r.city,
                r.state,
                r.source,
                r.date,
                r.pollutant_id,
                _round_or_none(r.daily_min),
                _round_or_none(r.daily_max),
                _round_or_none(r.daily_mean),
                _round_or_none(r.daily_median),
                _round_or_none(r.daily_p95),
                _round_or_none(r.clean_daily_min),
                _round_or_none(r.clean_daily_max),
                _round_or_none(r.clean_daily_mean),
                _round_or_none(r.clean_daily_median),
                _round_or_none(r.clean_daily_p95),
                int(r.sample_count),
                r.unit,
                _round_or_none(r.domain_cap),
                int(r.cpcb_cap_applied),
                int(r.robust_outlier_flag),
                _round_or_none(r.robust_upper_bound),
                r.cleaning_method,
                GROUNDING_CITATION,
            )
            for r in cleaned.itertuples(index=False)
        ]

        conn.execute("DELETE FROM air_daily_clean")
        conn.executemany(
            """
            INSERT OR REPLACE INTO air_daily_clean
            (city, state, source, date, pollutant_id, raw_daily_min, raw_daily_max,
             raw_daily_mean, raw_daily_median, raw_daily_p95, clean_daily_min,
             clean_daily_max, clean_daily_mean, clean_daily_median, clean_daily_p95,
             sample_count, unit, domain_cap, cpcb_cap_applied, robust_outlier_flag,
             robust_upper_bound, cleaning_method, citation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()

        stats = {
            "rows": len(rows),
            "cpcb_cap_rows": int(cleaned["cpcb_cap_applied"].sum()),
            "robust_outlier_rows": int(cleaned["robust_outlier_flag"].sum()),
            "cities": int(cleaned["city"].nunique()),
        }
        logger.info("Built air_daily_clean stats=%s", stats)
        return stats


def _recompute_clean_composite_aqi(pollutant_rows: pd.DataFrame) -> pd.DataFrame:
    records = []
    for key, group in pollutant_rows.groupby(["city", "state", "source", "date"], dropna=False):
        city, state, source, date = key
        values = {
            row.pollutant_id: float(row.clean_daily_mean)
            for row in group.itertuples(index=False)
            if pd.notna(row.clean_daily_mean)
        }
        result = calculate_aqi(values)
        aqi = result.get("aqi")
        if aqi is None:
            continue
        records.append(
            {
                "city": city,
                "state": state,
                "source": source,
                "date": date,
                "pollutant_id": "composite_aqi",
                "daily_min": aqi,
                "daily_max": aqi,
                "daily_mean": aqi,
                "daily_median": aqi,
                "daily_p95": aqi,
                "clean_daily_min": aqi,
                "clean_daily_max": aqi,
                "clean_daily_mean": aqi,
                "clean_daily_median": aqi,
                "clean_daily_p95": aqi,
                "sample_count": 1,
                "unit": "score",
                "domain_cap": CPCB_DOMAIN_CAPS["composite_aqi"],
                "cpcb_cap_applied": 0,
                "robust_outlier_flag": 0,
                "robust_upper_bound": CPCB_DOMAIN_CAPS["composite_aqi"],
                "cleaning_method": "recomputed_from_clean_pollutants",
            }
        )
    return pd.DataFrame.from_records(records)


def _round_or_none(value: object) -> float | None:
    if pd.isna(value):
        return None
    return round(float(value), 6)


if __name__ == "__main__":
    print(build_clean_air_daily_table())
