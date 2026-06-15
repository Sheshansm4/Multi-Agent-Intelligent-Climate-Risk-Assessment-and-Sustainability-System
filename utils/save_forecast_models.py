# -----------------------------------------------------------------------------
# MAICRAS-India | save_forecast_models.py
#
# Train and persist the three forecasting model bundles used by the dashboard:
# AQI, Weather, and GHG. Artifacts are saved under artifacts/models/.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import json
import os
import pickle
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pandas as pd

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils.aqi_forecast_model import DailyAQIForecaster
from utils.weather_forecast_model import DailyWeatherForecaster, WEATHER_VARIABLES
from utils.ghg_forecast_model import MonthlyGHGForecaster


MODEL_DIR = ROOT / "artifacts" / "models"
MANIFEST_PATH = MODEL_DIR / "manifest.json"
DB_PATH = ROOT / "knowledge_base" / "knowledge_base.db"


def save_pickle(path: Path, obj: Any) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    return path.stat().st_size


def train_save_aqi() -> dict[str, Any]:
    model = DailyAQIForecaster()
    trained = model.train(force=True)
    if not trained:
        return {"available": False, "reason": model.training_info.error}
    path = MODEL_DIR / "aqi_forecaster.pkl"
    size = save_pickle(path, model)
    return {
        "available": True,
        "path": str(path.relative_to(ROOT)),
        "size_bytes": size,
        "training_info": model.training_info.as_dict(),
        "targets": sorted(model.models.keys()),
    }


def load_weather_all_features() -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    placeholders = ",".join("?" for _ in WEATHER_VARIABLES)
    with sqlite3.connect(DB_PATH) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='weather_daily_summary'"
        ).fetchone()
        if not table_exists:
            return pd.DataFrame()
        df = pd.read_sql_query(
            f"""
            SELECT city, date, variable_id, daily_mean
            FROM weather_daily_summary
            WHERE variable_id IN ({placeholders})
            ORDER BY city, date
            """,
            conn,
            params=WEATHER_VARIABLES,
        )
    if df.empty:
        return df
    wide = df.pivot_table(index=["city", "date"], columns="variable_id", values="daily_mean", aggfunc="first").reset_index()
    wide["date"] = pd.to_datetime(wide["date"])
    for variable in WEATHER_VARIABLES:
        if variable not in wide.columns:
            wide[variable] = pd.NA
        wide[f"{variable}_lag_1"] = wide.groupby("city")[variable].shift(1)
        wide[f"{variable}_lag_7"] = wide.groupby("city")[variable].shift(7)
        wide[f"{variable}_roll_mean_7"] = wide.groupby("city")[variable].transform(lambda s: s.rolling(7, min_periods=1).mean())
        wide[f"{variable}_roll_mean_30"] = wide.groupby("city")[variable].transform(lambda s: s.rolling(30, min_periods=1).mean())
        wide[f"next_{variable}"] = wide.groupby("city")[variable].shift(-1)
    wide["month"] = wide["date"].dt.month
    wide["day_of_year"] = wide["date"].dt.dayofyear
    wide["year"] = wide["date"].dt.year
    return wide


def train_save_weather() -> dict[str, Any]:
    features = load_weather_all_features()
    if features.empty:
        return {"available": False, "reason": "weather_daily_summary has no rows"}
    train_df = features.dropna(subset=["next_temperature_2m"]).copy()
    if len(train_df) < 30:
        return {"available": False, "reason": "not enough weather rows"}

    model = DailyWeatherForecaster()
    model.feature_columns = model._build_feature_columns(train_df)
    model._prepare_features(train_df, fit=True)
    model.models = {}
    for target in WEATHER_VARIABLES:
        y_col = f"next_{target}"
        target_df = train_df.dropna(subset=[y_col])
        if len(target_df) < 30:
            continue
        X = model._prepare_features(target_df, fit=False)
        y = target_df[y_col].astype(float)
        from sklearn.ensemble import HistGradientBoostingRegressor

        reg = HistGradientBoostingRegressor(
            max_iter=model.max_iter,
            max_leaf_nodes=15,
            min_samples_leaf=10,
            l2_regularization=0.05,
            random_state=model.random_state,
        )
        reg.fit(X, y)
        model.models[target] = reg
    model.history = features
    model._trained_city = "__global__"
    model.training_info.trained = bool(model.models.get("temperature_2m"))
    model.training_info.city = "__global__"
    model.training_info.rows = int(len(train_df))
    model.training_info.start_date = str(features["date"].min().date())
    model.training_info.end_date = str(features["date"].max().date())
    model.training_info.targets = sorted(model.models.keys())
    if not model.training_info.trained:
        return {"available": False, "reason": "weather model target not trained"}

    path = MODEL_DIR / "weather_forecaster.pkl"
    size = save_pickle(path, model)
    return {
        "available": True,
        "path": str(path.relative_to(ROOT)),
        "size_bytes": size,
        "training_info": model.training_info.as_dict(),
        "targets": sorted(model.models.keys()),
    }


def load_ghg_all_features() -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    with sqlite3.connect(DB_PATH) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_timeseries'"
        ).fetchone()
        if not table_exists:
            return pd.DataFrame()
        df = pd.read_sql_query(
            """
            SELECT city, inventory_year, month, SUM(emissions_quantity_ton) AS emissions_ton
            FROM city_ghg_timeseries
            GROUP BY city, inventory_year, month
            ORDER BY city, inventory_year, month
            """,
            conn,
        )
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["inventory_year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01")
    return df.sort_values(["city", "date"])


def train_save_ghg() -> dict[str, Any]:
    raw = load_ghg_all_features()
    if raw.empty:
        return {"available": False, "reason": "city_ghg_timeseries has no rows"}
    helper = MonthlyGHGForecaster()
    frames = [helper._add_features(group.sort_values("date")) for _, group in raw.groupby("city")]
    features = pd.concat(frames, ignore_index=True)
    train_df = features.dropna(subset=["next_emissions_ton"]).copy()
    if len(train_df) < 24:
        return {"available": False, "reason": "not enough GHG monthly rows"}

    model = MonthlyGHGForecaster()
    model.feature_columns = ["emissions_ton", "lag_1", "lag_3", "lag_12", "roll_mean_3", "roll_mean_12", "month", "year"]
    X = model._prepare_features(train_df, fit=True)
    y = train_df["next_emissions_ton"].astype(float).clip(lower=0)
    from sklearn.ensemble import HistGradientBoostingRegressor

    model.model = HistGradientBoostingRegressor(
        max_iter=model.max_iter,
        max_leaf_nodes=15,
        min_samples_leaf=8,
        l2_regularization=0.05,
        random_state=model.random_state,
    )
    model.model.fit(X, y)
    model.history = features
    model._trained_city = "__global__"
    model.training_info.trained = True
    model.training_info.city = "__global__"
    model.training_info.rows = int(len(train_df))
    model.training_info.start_date = str(features["date"].min().date())
    model.training_info.end_date = str(features["date"].max().date())

    path = MODEL_DIR / "ghg_forecaster.pkl"
    size = save_pickle(path, model)
    return {
        "available": True,
        "path": str(path.relative_to(ROOT)),
        "size_bytes": size,
        "training_info": model.training_info.as_dict(),
        "targets": ["emissions_ton"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and save AQI, Weather, and GHG forecaster artifacts.")
    parser.add_argument("--only", choices=["all", "aqi", "weather", "ghg"], default="all")
    args = parser.parse_args()

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {"generated_at": pd.Timestamp.utcnow().isoformat(), "models": {}}
    tasks = ["aqi", "weather", "ghg"] if args.only == "all" else [args.only]
    for task in tasks:
        print(f"Training {task} model...")
        if task == "aqi":
            manifest["models"]["aqi"] = train_save_aqi()
        elif task == "weather":
            manifest["models"]["weather"] = train_save_weather()
        elif task == "ghg":
            manifest["models"]["ghg"] = train_save_ghg()
        print(json.dumps(manifest["models"][task], indent=2)[:1200])
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
