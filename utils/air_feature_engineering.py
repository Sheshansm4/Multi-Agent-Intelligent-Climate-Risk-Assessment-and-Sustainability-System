# -----------------------------------------------------------------------------
# MAICRAS-India | air_feature_engineering.py
#
# Builds clean, ML-ready daily AQI features.
# Prefers air_daily_clean; falls back to air_daily_summary if cleaning has not run.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.helpers import calculate_aqi, get_logger


logger = get_logger("AirFeatureEngineering")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")

AQ_POLLUTANTS = [
    "pm2_5",
    "pm10",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "carbon_monoxide",
    "ammonia",
]

PRACTICAL_CAPS = {
    "pm2_5": 500.0,
    "pm10": 600.0,
    "nitrogen_dioxide": 800.0,
    "sulphur_dioxide": 2100.0,
    "ozone": 1000.0,
    "carbon_monoxide": 50000.0,
    "ammonia": 2400.0,
}

STANDARD_THRESHOLDS = {
    "pm2_5": 60.0,
    "pm10": 100.0,
    "nitrogen_dioxide": 80.0,
    "sulphur_dioxide": 80.0,
    "ozone": 100.0,
    "carbon_monoxide": 2000.0,
    "ammonia": 400.0,
}


def load_air_daily_features(
    source_preference: tuple[str, ...] = ("OpenWeather_Global", "OpenMeteo_AirQuality"),
    city: str | None = None,
) -> pd.DataFrame:
    """Return a clean daily feature matrix for forecasting."""
    params = AQ_POLLUTANTS + ["composite_aqi"]
    city_filter = ""
    if city:
        city_filter = "AND city = ?"
        params.append(city)

    with sqlite3.connect(DB_PATH) as conn:
        source_table = _preferred_air_daily_table(conn)
        if source_table == "air_daily_clean":
            sql = """
                SELECT city, state, source, date, pollutant_id,
                       clean_daily_mean AS daily_mean,
                       clean_daily_max AS daily_max,
                       clean_daily_p95 AS daily_p95,
                       sample_count,
                       cpcb_cap_applied,
                       robust_outlier_flag
                FROM air_daily_clean
                WHERE pollutant_id IN ({})
                {}
            """.format(",".join("?" for _ in AQ_POLLUTANTS + ["composite_aqi"]), city_filter)
        else:
            sql = """
                SELECT city, state, source, date, pollutant_id, daily_mean, daily_max, daily_p95, sample_count,
                       0 AS cpcb_cap_applied,
                       0 AS robust_outlier_flag
                FROM air_daily_summary
                WHERE pollutant_id IN ({})
                {}
            """.format(",".join("?" for _ in AQ_POLLUTANTS + ["composite_aqi"]), city_filter)
        df = pd.read_sql_query(sql, conn, params=params)

    if df.empty:
        logger.warning("%s is empty", source_table if "source_table" in locals() else "air_daily_summary")
        return df

    df["date"] = pd.to_datetime(df["date"])
    source_rank = {source: i for i, source in enumerate(source_preference)}
    df["source_rank"] = df["source"].map(source_rank).fillna(len(source_rank)).astype(int)
    df = df.sort_values(["city", "date", "pollutant_id", "source_rank"])
    df = df.drop_duplicates(["city", "date", "pollutant_id"], keep="first")

    wide = df.pivot_table(
        index=["city", "state", "date"],
        columns="pollutant_id",
        values="daily_mean",
        aggfunc="first",
    ).reset_index()

    flag_wide = df.pivot_table(
        index=["city", "state", "date"],
        columns="pollutant_id",
        values=["cpcb_cap_applied", "robust_outlier_flag"],
        aggfunc="max",
        fill_value=0,
    )
    flag_wide.columns = [f"{pollutant}_{flag}" for flag, pollutant in flag_wide.columns]
    flag_wide = flag_wide.reset_index()
    wide = wide.merge(flag_wide, on=["city", "state", "date"], how="left")

    for pollutant, cap in PRACTICAL_CAPS.items():
        if pollutant not in wide.columns:
            wide[pollutant] = pd.NA
        numeric_values = pd.to_numeric(wide[pollutant], errors="coerce")
        wide[f"{pollutant}_was_clipped"] = numeric_values.gt(cap).fillna(False)
        wide[pollutant] = numeric_values.clip(lower=0, upper=cap)
        threshold = STANDARD_THRESHOLDS.get(pollutant)
        if threshold is not None:
            wide[f"{pollutant}_exceeds_standard"] = wide[pollutant].gt(threshold).fillna(False)

    wide["computed_daily_aqi"] = wide.apply(_compute_daily_aqi, axis=1)
    if "composite_aqi" not in wide.columns:
        wide["composite_aqi"] = wide["computed_daily_aqi"]
    wide["target_aqi"] = wide["composite_aqi"].fillna(wide["computed_daily_aqi"])

    wide = wide.sort_values(["city", "date"])
    for col in ["target_aqi", "pm2_5", "pm10", "ozone", "carbon_monoxide"]:
        if col not in wide.columns:
            continue
        wide[f"{col}_lag_1"] = wide.groupby("city")[col].shift(1)
        wide[f"{col}_lag_7"] = wide.groupby("city")[col].shift(7)
        wide[f"{col}_roll_mean_7"] = wide.groupby("city")[col].transform(lambda s: s.rolling(7, min_periods=1).mean())
        wide[f"{col}_roll_mean_30"] = wide.groupby("city")[col].transform(lambda s: s.rolling(30, min_periods=1).mean())

    wide["month"] = wide["date"].dt.month
    wide["day_of_year"] = wide["date"].dt.dayofyear
    wide["year"] = wide["date"].dt.year

    return wide


def _preferred_air_daily_table(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='air_daily_clean'"
    ).fetchone()
    if row:
        count = conn.execute("SELECT COUNT(*) FROM air_daily_clean").fetchone()[0]
        if count:
            return "air_daily_clean"
    return "air_daily_summary"


def _compute_daily_aqi(row: pd.Series) -> float | None:
    values = {p: row[p] for p in AQ_POLLUTANTS if p in row and pd.notna(row[p])}
    if not values:
        return None
    return calculate_aqi(values).get("aqi")


if __name__ == "__main__":
    features = load_air_daily_features()
    print(features.shape)
    print(features.head().to_string())
