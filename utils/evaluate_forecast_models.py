# -----------------------------------------------------------------------------
# MAICRAS-India | evaluate_forecast_models.py
#
# Standalone backtests for the three dashboard forecasting models:
# AQI, Weather, and GHG. This does not modify dashboard UI.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils.air_feature_engineering import AQ_POLLUTANTS, load_air_daily_features
from utils.aqi_forecast_model import DailyAQIForecaster
from utils.helpers import calculate_aqi
from utils.weather_forecast_model import WEATHER_VARIABLES, DailyWeatherForecaster, classify_weather
from utils.ghg_forecast_model import MonthlyGHGForecaster


DB_PATH = ROOT / "knowledge_base" / "knowledge_base.db"
OUT_JSON = ROOT / "artifacts" / "model_evaluation_report.json"
OUT_MD = ROOT / "artifacts" / "model_evaluation_report.md"


def aqi_category(value: float) -> str:
    if value <= 100:
        return "Good"
    if value <= 200:
        return "Moderate"
    if value <= 300:
        return "Poor"
    if value <= 400:
        return "Unhealthy"
    if value <= 500:
        return "Severe"
    return "Hazardous"


def regression_metrics(y_true, y_pred) -> dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(mean_squared_error(y_true, y_pred) ** 0.5), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "n": int(len(y_true)),
    }


def time_split(df: pd.DataFrame, date_col: str, test_fraction: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.sort_values(date_col).copy()
    split_idx = max(1, min(len(df) - 1, int(len(df) * (1 - test_fraction))))
    return df.iloc[:split_idx].copy(), df.iloc[split_idx:].copy()


def cap_rows(df: pd.DataFrame, max_rows: int | None, date_col: str) -> pd.DataFrame:
    if not max_rows or len(df) <= max_rows:
        return df
    return df.sort_values(date_col).tail(max_rows).copy()


def evaluate_aqi(max_rows: int | None, test_fraction: float) -> dict[str, Any]:
    features = load_air_daily_features()
    if features.empty:
        return {"available": False, "reason": "air_daily_clean / air_daily_summary produced no features"}
    features = cap_rows(features, max_rows, "date")
    features = features.sort_values(["city", "date"]).copy()
    for target in ["target_aqi", *AQ_POLLUTANTS]:
        if target not in features.columns:
            features[target] = np.nan
        features[f"next_{target}"] = features.groupby("city")[target].shift(-1)
    df = features.dropna(subset=["next_target_aqi"]).copy()
    train_df, test_df = time_split(df, "date", test_fraction)

    forecaster = DailyAQIForecaster()
    forecaster.feature_columns = forecaster._build_feature_columns(train_df)
    forecaster._prepare_features(train_df, fit=True)

    targets = ["target_aqi", *AQ_POLLUTANTS]
    metrics: dict[str, Any] = {}
    predictions: dict[str, np.ndarray] = {}
    for target in targets:
        y_col = f"next_{target}"
        target_train = train_df.dropna(subset=[y_col])
        target_test = test_df.dropna(subset=[y_col])
        if len(target_train) < 30 or target_test.empty:
            continue
        model = HistGradientBoostingRegressor(
            max_iter=80,
            max_leaf_nodes=31,
            min_samples_leaf=20,
            l2_regularization=0.05,
            random_state=42,
        )
        X_train = forecaster._prepare_features(target_train, fit=False)
        X_test = forecaster._prepare_features(target_test, fit=False)
        y_train = target_train[y_col].astype(float).clip(lower=0)
        y_test = target_test[y_col].astype(float).clip(lower=0)
        model.fit(X_train, y_train)
        y_pred = np.clip(model.predict(X_test), 0, None)
        metrics[target] = regression_metrics(y_test, y_pred)
        if target == "target_aqi":
            predictions["target_aqi_true"] = y_test.to_numpy()
            predictions["target_aqi_pred"] = y_pred

    if "target_aqi_true" in predictions:
        actual_labels = [aqi_category(v) for v in predictions["target_aqi_true"]]
        pred_labels = [aqi_category(v) for v in predictions["target_aqi_pred"]]
        metrics["aqi_category_accuracy"] = round(float(accuracy_score(actual_labels, pred_labels)), 4)

    return {
        "available": True,
        "source": "air_daily_clean via utils.air_feature_engineering",
        "model": "HistGradientBoostingRegressor one-step held-out backtest",
        "rows_total": int(len(df)),
        "rows_train": int(len(train_df)),
        "rows_test": int(len(test_df)),
        "cities": int(df["city"].nunique()),
        "date_start": str(df["date"].min().date()),
        "date_end": str(df["date"].max().date()),
        "metrics": metrics,
    }


def load_weather_features_all(max_rows: int | None) -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    with sqlite3.connect(DB_PATH) as conn:
        placeholders = ",".join("?" for _ in WEATHER_VARIABLES)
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
    if max_rows and len(wide) > max_rows:
        wide = wide.sort_values("date").tail(max_rows).copy()
    for variable in WEATHER_VARIABLES:
        if variable not in wide.columns:
            wide[variable] = np.nan
        wide[f"{variable}_lag_1"] = wide.groupby("city")[variable].shift(1)
        wide[f"{variable}_lag_7"] = wide.groupby("city")[variable].shift(7)
        wide[f"{variable}_roll_mean_7"] = wide.groupby("city")[variable].transform(lambda s: s.rolling(7, min_periods=1).mean())
        wide[f"{variable}_roll_mean_30"] = wide.groupby("city")[variable].transform(lambda s: s.rolling(30, min_periods=1).mean())
    wide["month"] = wide["date"].dt.month
    wide["day_of_year"] = wide["date"].dt.dayofyear
    wide["year"] = wide["date"].dt.year
    return wide


def evaluate_weather(max_rows: int | None, test_fraction: float) -> dict[str, Any]:
    features = load_weather_features_all(max_rows)
    if features.empty:
        return {"available": False, "reason": "weather_daily_summary produced no features"}
    features = features.sort_values(["city", "date"]).copy()
    targets = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
    for target in WEATHER_VARIABLES:
        if target not in features.columns:
            features[target] = np.nan
        features[f"next_{target}"] = features.groupby("city")[target].shift(-1)
    df = features.dropna(subset=["next_temperature_2m"]).copy()
    train_df, test_df = time_split(df, "date", test_fraction)

    forecaster = DailyWeatherForecaster()
    forecaster.feature_columns = forecaster._build_feature_columns(train_df)
    forecaster._prepare_features(train_df, fit=True)

    metrics: dict[str, Any] = {}
    weather_actual_rows = []
    weather_pred_rows = []
    for target in targets:
        y_col = f"next_{target}"
        target_train = train_df.dropna(subset=[y_col])
        target_test = test_df.dropna(subset=[y_col])
        if len(target_train) < 30 or target_test.empty:
            continue
        model = HistGradientBoostingRegressor(
            max_iter=40,
            max_leaf_nodes=15,
            min_samples_leaf=10,
            l2_regularization=0.05,
            random_state=42,
        )
        X_train = forecaster._prepare_features(target_train, fit=False)
        X_test = forecaster._prepare_features(target_test, fit=False)
        y_train = target_train[y_col].astype(float)
        y_test = target_test[y_col].astype(float)
        model.fit(X_train, y_train)
        y_pred = np.clip(model.predict(X_test), 0, None)
        metrics[target] = regression_metrics(y_test, y_pred)
        tmp = target_test[["city", "date"]].copy()
        tmp[target] = y_test.to_numpy()
        weather_actual_rows.append(tmp)
        tmp_pred = target_test[["city", "date"]].copy()
        tmp_pred[target] = y_pred
        weather_pred_rows.append(tmp_pred)

    if weather_actual_rows and weather_pred_rows:
        actual = weather_actual_rows[0]
        pred = weather_pred_rows[0]
        for frame in weather_actual_rows[1:]:
            actual = actual.merge(frame, on=["city", "date"], how="outer")
        for frame in weather_pred_rows[1:]:
            pred = pred.merge(frame, on=["city", "date"], how="outer")
        actual_labels = actual.dropna(subset=["temperature_2m", "precipitation", "wind_speed_10m"]).apply(lambda r: classify_weather(r.to_dict())["overall_risk"], axis=1)
        pred_labels = pred.dropna(subset=["temperature_2m", "precipitation", "wind_speed_10m"]).apply(lambda r: classify_weather(r.to_dict())["overall_risk"], axis=1)
        n = min(len(actual_labels), len(pred_labels))
        if n:
            metrics["weather_risk_category_accuracy"] = round(float(accuracy_score(actual_labels.iloc[:n], pred_labels.iloc[:n])), 4)

    return {
        "available": True,
        "source": "weather_daily_summary",
        "model": "HistGradientBoostingRegressor one-step held-out backtest",
        "rows_total": int(len(df)),
        "rows_train": int(len(train_df)),
        "rows_test": int(len(test_df)),
        "cities": int(df["city"].nunique()),
        "date_start": str(df["date"].min().date()),
        "date_end": str(df["date"].max().date()),
        "metrics": metrics,
    }


def load_ghg_features_all() -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    with sqlite3.connect(DB_PATH) as conn:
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


def evaluate_ghg(test_fraction: float) -> dict[str, Any]:
    features = load_ghg_features_all()
    if features.empty:
        return {"available": False, "reason": "city_ghg_timeseries produced no features"}
    frames = []
    helper = MonthlyGHGForecaster()
    for _, group in features.groupby("city"):
        frames.append(helper._add_features(group.sort_values("date")))
    df = pd.concat(frames, ignore_index=True).dropna(subset=["next_emissions_ton"])
    train_df, test_df = time_split(df, "date", test_fraction)
    helper.feature_columns = ["emissions_ton", "lag_1", "lag_3", "lag_12", "roll_mean_3", "roll_mean_12", "month", "year"]
    helper._prepare_features(train_df, fit=True)
    model = HistGradientBoostingRegressor(
        max_iter=80,
        max_leaf_nodes=15,
        min_samples_leaf=8,
        l2_regularization=0.05,
        random_state=42,
    )
    X_train = helper._prepare_features(train_df, fit=False)
    X_test = helper._prepare_features(test_df, fit=False)
    y_train = train_df["next_emissions_ton"].astype(float).clip(lower=0)
    y_test = test_df["next_emissions_ton"].astype(float).clip(lower=0)
    model.fit(X_train, y_train)
    y_pred = np.clip(model.predict(X_test), 0, None)
    metrics = regression_metrics(y_test, y_pred)
    nonzero = y_test.replace(0, np.nan)
    metrics["mape"] = round(float((np.abs((y_test - y_pred) / nonzero).dropna()).mean() * 100), 4)
    return {
        "available": True,
        "source": "city_ghg_timeseries",
        "model": "HistGradientBoostingRegressor one-step monthly held-out backtest",
        "rows_total": int(len(df)),
        "rows_train": int(len(train_df)),
        "rows_test": int(len(test_df)),
        "cities": int(df["city"].nunique()),
        "date_start": str(df["date"].min().date()),
        "date_end": str(df["date"].max().date()),
        "metrics": {"emissions_ton": metrics},
    }


def write_markdown(report: dict[str, Any]) -> None:
    lines = ["# Model Evaluation Report", ""]
    lines.append(f"Generated at: `{report['generated_at']}`")
    lines.append("")
    for name in ["aqi", "weather", "ghg"]:
        section = report[name]
        lines.append(f"## {name.upper()}")
        if not section.get("available"):
            lines.append(f"- Unavailable: {section.get('reason')}")
            lines.append("")
            continue
        lines.append(f"- Source: `{section['source']}`")
        lines.append(f"- Model: `{section['model']}`")
        lines.append(f"- Rows: train `{section['rows_train']:,}`, test `{section['rows_test']:,}`, total `{section['rows_total']:,}`")
        lines.append(f"- Cities: `{section['cities']}`")
        lines.append(f"- Date range: `{section['date_start']}` to `{section['date_end']}`")
        lines.append("")
        lines.append("| Metric Target | MAE | RMSE | R2 | N | Extra |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for target, metrics in section["metrics"].items():
            if isinstance(metrics, dict):
                extra = ""
                if "mape" in metrics:
                    extra = f"MAPE={metrics['mape']}%"
                lines.append(f"| {target} | {metrics.get('mae', '')} | {metrics.get('rmse', '')} | {metrics.get('r2', '')} | {metrics.get('n', '')} | {extra} |")
            else:
                lines.append(f"| {target} |  |  |  |  | {metrics} |")
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate AQI, Weather, and GHG forecast models.")
    parser.add_argument("--max-aqi-rows", type=int, default=200_000, help="Use latest N AQI feature rows for faster backtest; 0 means all.")
    parser.add_argument("--max-weather-rows", type=int, default=120_000, help="Use latest N weather city-day rows for faster backtest; 0 means all.")
    parser.add_argument("--test-fraction", type=float, default=0.2)
    args = parser.parse_args()

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "settings": {
            "max_aqi_rows": args.max_aqi_rows,
            "max_weather_rows": args.max_weather_rows,
            "test_fraction": args.test_fraction,
        },
        "aqi": evaluate_aqi(args.max_aqi_rows or None, args.test_fraction),
        "weather": evaluate_weather(args.max_weather_rows or None, args.test_fraction),
        "ghg": evaluate_ghg(args.test_fraction),
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown(report)
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")


if __name__ == "__main__":
    main()
