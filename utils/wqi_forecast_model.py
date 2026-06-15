# -----------------------------------------------------------------------------
# MAICRAS-India | wqi_forecast_model.py
#
# City-specific WQI forecaster trained from daily aggregates of water_history.
# -----------------------------------------------------------------------------

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import os
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from sklearn.ensemble import HistGradientBoostingRegressor

from utils.helpers import WATER_WEIGHTS, calculate_wqi, get_logger


logger = get_logger("DailyWQIForecaster")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")

WQ_PARAMETERS = [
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


@dataclass
class WQITrainingInfo:
    trained: bool = False
    rows: int = 0
    city: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    targets: list[str] | None = None
    source: str = "water_history daily aggregates"
    model: str = "HistGradientBoostingRegressor recursive daily forecast"
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "trained": self.trained,
            "rows": self.rows,
            "city": self.city,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "targets": self.targets or [],
            "source": self.source,
            "model": self.model,
            "error": self.error,
        }


class DailyWQIForecaster:
    target_columns = ["target_wqi", *WQ_PARAMETERS]

    def __init__(self, max_iter: int = 40, random_state: int = 42):
        self.max_iter = max_iter
        self.random_state = random_state
        self.models: dict[str, HistGradientBoostingRegressor] = {}
        self.feature_columns: list[str] = []
        self.feature_medians: pd.Series | None = None
        self.history: pd.DataFrame | None = None
        self._trained_city: str | None = None
        self.training_info = WQITrainingInfo(targets=self.target_columns)

    def forecast_city(self, city: str, horizon_days: int = 30) -> dict[str, Any]:
        if not self.train_for_city(city):
            return {
                "city": city,
                "horizon_days": horizon_days,
                "available": False,
                "training_info": self.training_info.as_dict(),
                "daily": [],
            }

        assert self.history is not None
        city_hist = self.history.sort_values("date")
        current = city_hist.iloc[-1].copy()
        recent = city_hist[["date", "target_wqi", *WQ_PARAMETERS]].tail(30).copy()
        daily: list[dict[str, Any]] = []

        for _ in range(max(1, int(horizon_days))):
            next_date = pd.Timestamp(current["date"]) + timedelta(days=1)
            feature_row = self._make_future_feature_row(city, next_date, recent)
            X_next = self._prepare_features(pd.DataFrame([feature_row]), fit=False)

            predicted: dict[str, float] = {}
            for target, model in self.models.items():
                val = float(model.predict(X_next)[0])
                predicted[target] = max(0.0, val)

            params = {
                p: predicted.get(p, float(recent[p].dropna().iloc[-1]) if p in recent and recent[p].notna().any() else np.nan)
                for p in WQ_PARAMETERS
            }
            calculated = calculate_wqi({k: v for k, v in params.items() if pd.notna(v)})
            predicted_wqi = calculated.get("wqi") or predicted.get("target_wqi") or 0.0
            sub_scores = calculated.get("sub_scores", {})
            primary = max(sub_scores, key=sub_scores.get) if sub_scores else None

            row = {
                "date": str(next_date.date()),
                "predicted_wqi": round(float(predicted_wqi), 1),
                "wqi_category": calculated.get("category", self._category_from_wqi(predicted_wqi)),
                "primary_pollutant": primary,
                "parameters": {p: round(float(v), 4) for p, v in params.items() if pd.notna(v)},
            }
            daily.append(row)

            append_row = {"date": next_date, "target_wqi": predicted_wqi, **params}
            recent = pd.concat([recent, pd.DataFrame([append_row])], ignore_index=True).tail(30)
            current["date"] = next_date

        endpoint = daily[-1] if daily else {}
        result = {
            "city": city,
            "horizon_days": horizon_days,
            "available": True,
            "training_info": self.training_info.as_dict(),
            "latest_observed_date": str(pd.Timestamp(city_hist.iloc[-1]["date"]).date()),
            "forecast_date": endpoint.get("date"),
            "predicted_wqi": endpoint.get("predicted_wqi"),
            "wqi_category": endpoint.get("wqi_category"),
            "primary_pollutant": endpoint.get("primary_pollutant"),
            "parameters": endpoint.get("parameters", {}),
            "daily": daily,
        }
        result.update(endpoint.get("parameters", {}))
        return result

    def train_for_city(self, city: str, force: bool = False) -> bool:
        city_key = city.lower()
        if self.training_info.trained and self._trained_city == city_key and not force:
            return True

        try:
            features = self._load_daily_features(city)
            if features.empty:
                self.training_info = WQITrainingInfo(targets=self.target_columns, city=city, error=f"no water history for {city}")
                return False

            features = features.sort_values("date").copy()
            for target in self.target_columns:
                if target not in features.columns:
                    features[target] = np.nan
                features[f"next_{target}"] = features[target].shift(-1)

            train_df = features.dropna(subset=["next_target_wqi"]).copy()
            if len(train_df) < 30:
                self.training_info = WQITrainingInfo(
                    targets=self.target_columns,
                    city=city,
                    rows=int(len(train_df)),
                    error=f"not enough daily water rows for {city}",
                )
                return False

            self.feature_columns = self._build_feature_columns(train_df)
            self._prepare_features(train_df, fit=True)
            self.models = {}

            for target in self.target_columns:
                y_col = f"next_{target}"
                target_df = train_df.dropna(subset=[y_col])
                if len(target_df) < 30:
                    continue
                X_target = self._prepare_features(target_df, fit=False)
                y = target_df[y_col].astype(float).clip(lower=0)
                model = HistGradientBoostingRegressor(
                    max_iter=self.max_iter,
                    max_leaf_nodes=15,
                    min_samples_leaf=10,
                    l2_regularization=0.05,
                    random_state=self.random_state,
                )
                model.fit(X_target, y)
                self.models[target] = model

            self.history = features
            self._trained_city = city_key
            self.training_info = WQITrainingInfo(
                trained=bool(self.models.get("target_wqi")),
                rows=int(len(train_df)),
                city=city,
                start_date=str(features["date"].min().date()),
                end_date=str(features["date"].max().date()),
                targets=sorted(self.models.keys()),
            )
            if not self.training_info.trained:
                self.training_info.error = f"WQI target model was not trained for {city}"
            return self.training_info.trained
        except Exception as exc:
            logger.exception("City daily WQI training failed")
            self.training_info = WQITrainingInfo(targets=self.target_columns, city=city, error=str(exc))
            return False

    def _load_daily_features(self, city: str) -> pd.DataFrame:
        placeholders = ",".join("?" for _ in WQ_PARAMETERS)
        params = [city, *WQ_PARAMETERS]
        with sqlite3.connect(DB_PATH) as conn:
            df = pd.read_sql_query(
                f"""
                SELECT city, date(timestamp) AS date, parameter, AVG(value) AS daily_mean
                FROM water_history
                WHERE city = ? AND parameter IN ({placeholders})
                GROUP BY city, date(timestamp), parameter
                ORDER BY date(timestamp)
                """,
                conn,
                params=params,
            )

        if df.empty:
            return df

        wide = df.pivot_table(index=["city", "date"], columns="parameter", values="daily_mean", aggfunc="first").reset_index()
        wide["date"] = pd.to_datetime(wide["date"])
        for p in WQ_PARAMETERS:
            if p not in wide.columns:
                wide[p] = np.nan

        wide["target_wqi"] = wide.apply(lambda r: calculate_wqi({p: r[p] for p in WQ_PARAMETERS if pd.notna(r[p])}).get("wqi"), axis=1)
        wide = wide.dropna(subset=["target_wqi"]).sort_values("date")

        for col in ["target_wqi", *WQ_PARAMETERS]:
            wide[f"{col}_lag_1"] = wide[col].shift(1)
            wide[f"{col}_lag_7"] = wide[col].shift(7)
            wide[f"{col}_roll_mean_7"] = wide[col].rolling(7, min_periods=1).mean()
            wide[f"{col}_roll_mean_30"] = wide[col].rolling(30, min_periods=1).mean()

        wide["month"] = wide["date"].dt.month
        wide["day_of_year"] = wide["date"].dt.dayofyear
        wide["year"] = wide["date"].dt.year
        return wide

    def _build_feature_columns(self, df: pd.DataFrame) -> list[str]:
        base = ["target_wqi", *WQ_PARAMETERS, "month", "day_of_year", "year"]
        engineered = [
            c
            for c in df.columns
            if c.endswith("_lag_1")
            or c.endswith("_lag_7")
            or c.endswith("_roll_mean_7")
            or c.endswith("_roll_mean_30")
        ]
        return sorted(set(base + engineered))

    def _prepare_features(self, df: pd.DataFrame, fit: bool) -> pd.DataFrame:
        X = df.reindex(columns=self.feature_columns, fill_value=0).copy()
        X = X.apply(pd.to_numeric, errors="coerce")
        if fit:
            self.feature_medians = X.median(numeric_only=True).fillna(0)
        if self.feature_medians is not None:
            X = X.fillna(self.feature_medians)
        return X.fillna(0)

    def _make_future_feature_row(self, city: str, date: pd.Timestamp, recent: pd.DataFrame) -> dict[str, Any]:
        row: dict[str, Any] = {
            "city": city,
            "date": date,
            "month": int(date.month),
            "day_of_year": int(date.dayofyear),
            "year": int(date.year),
        }
        for col in ["target_wqi", *WQ_PARAMETERS]:
            series = recent[col].dropna() if col in recent else pd.Series(dtype=float)
            last = float(series.iloc[-1]) if not series.empty else 0.0
            row[col] = last
            row[f"{col}_lag_1"] = last
            row[f"{col}_lag_7"] = float(series.iloc[-7]) if len(series) >= 7 else last
            row[f"{col}_roll_mean_7"] = float(series.tail(7).mean()) if not series.empty else last
            row[f"{col}_roll_mean_30"] = float(series.tail(30).mean()) if not series.empty else last
        return row

    @staticmethod
    def _category_from_wqi(wqi: float) -> str:
        if wqi <= 25:
            return "Good"
        if wqi <= 50:
            return "Moderate"
        if wqi <= 70:
            return "Poor"
        if wqi <= 90:
            return "Unhealthy"
        if wqi <= 120:
            return "Severe"
        return "Hazardous"


_daily_wqi_forecaster: DailyWQIForecaster | None = None


def get_daily_wqi_forecaster() -> DailyWQIForecaster:
    global _daily_wqi_forecaster
    if _daily_wqi_forecaster is None:
        _daily_wqi_forecaster = DailyWQIForecaster()
    return _daily_wqi_forecaster
