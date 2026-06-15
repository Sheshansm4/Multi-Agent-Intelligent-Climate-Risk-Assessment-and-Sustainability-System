# -----------------------------------------------------------------------------
# MAICRAS-India | aqi_forecast_model.py
#
# Daily AQI and pollutant forecaster trained from cleaned daily AQI features.
# Raw historical rows stay untouched; this model consumes the cleaned feature
# layer from utils.air_feature_engineering.
# -----------------------------------------------------------------------------

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import os
from typing import Any

import numpy as np
import pandas as pd

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from sklearn.ensemble import HistGradientBoostingRegressor

from utils.air_feature_engineering import AQ_POLLUTANTS, load_air_daily_features
from utils.helpers import calculate_aqi, get_logger


logger = get_logger("DailyAQIForecaster")


DASHBOARD_AIR_ALIASES = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
    "carbon_monoxide": "co",
    "ammonia": "nh3",
}


@dataclass
class ForecastTrainingInfo:
    trained: bool = False
    rows: int = 0
    cities: int = 0
    start_date: str | None = None
    end_date: str | None = None
    targets: list[str] | None = None
    source: str = "air_daily_clean via utils.air_feature_engineering"
    model: str = "HistGradientBoostingRegressor recursive daily forecast"
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "trained": self.trained,
            "rows": self.rows,
            "cities": self.cities,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "targets": self.targets or [],
            "source": self.source,
            "model": self.model,
            "error": self.error,
        }


class DailyAQIForecaster:
    """Forecast next days/weeks/months AQI from cleaned daily pollutant history."""

    target_columns = ["target_aqi", *AQ_POLLUTANTS]

    def __init__(self, max_iter: int = 80, random_state: int = 42):
        self.max_iter = max_iter
        self.random_state = random_state
        self.models: dict[str, HistGradientBoostingRegressor] = {}
        self.feature_columns: list[str] = []
        self.feature_medians: pd.Series | None = None
        self.history: pd.DataFrame | None = None
        self._trained_city: str | None = None
        self.training_info = ForecastTrainingInfo(targets=self.target_columns)

    def train(self, force: bool = False) -> bool:
        if self.training_info.trained and not force:
            return True

        try:
            features = load_air_daily_features()
            if features.empty:
                self.training_info.error = "clean daily AQI feature table has no rows"
                return False

            features = features.sort_values(["city", "date"]).copy()
            for target in self.target_columns:
                if target not in features.columns:
                    features[target] = np.nan
                features[f"next_{target}"] = features.groupby("city")[target].shift(-1)

            train_df = features.dropna(subset=["next_target_aqi"]).copy()
            if train_df.empty:
                self.training_info.error = "not enough sequential daily rows for AQI training"
                return False

            self.feature_columns = self._build_feature_columns(train_df)
            X = self._prepare_features(train_df, fit=True)

            self.models = {}
            for target in self.target_columns:
                y_col = f"next_{target}"
                if y_col not in train_df.columns:
                    continue
                target_df = train_df.dropna(subset=[y_col])
                if target_df.empty:
                    continue
                X_target = self._prepare_features(target_df, fit=False)
                y = target_df[y_col].astype(float).clip(lower=0)
                model = HistGradientBoostingRegressor(
                    max_iter=self.max_iter,
                    max_leaf_nodes=31,
                    min_samples_leaf=20,
                    l2_regularization=0.05,
                    random_state=self.random_state,
                )
                model.fit(X_target, y)
                self.models[target] = model

            self.history = features
            self.training_info = ForecastTrainingInfo(
                trained=bool(self.models.get("target_aqi")),
                rows=int(len(train_df)),
                cities=int(features["city"].nunique()),
                start_date=str(features["date"].min().date()),
                end_date=str(features["date"].max().date()),
                targets=sorted(self.models.keys()),
            )
            if not self.training_info.trained:
                self.training_info.error = "AQI target model was not trained"
            return self.training_info.trained
        except Exception as exc:
            logger.exception("Daily AQI training failed")
            self.training_info.error = str(exc)
            return False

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
        if city_hist.empty:
            return {
                "city": city,
                "horizon_days": horizon_days,
                "available": False,
                "reason": "city not found in clean daily AQI feature table",
                "training_info": self.training_info.as_dict(),
                "daily": [],
            }

        current = city_hist.iloc[-1].copy()
        state = str(current.get("state", ""))
        recent = city_hist[["date", "target_aqi", *AQ_POLLUTANTS]].tail(30).copy()
        daily: list[dict[str, Any]] = []

        for _ in range(max(1, int(horizon_days))):
            next_date = pd.Timestamp(current["date"]) + timedelta(days=1)
            feature_row = self._make_future_feature_row(city, state, next_date, recent)
            X_next = self._prepare_features(pd.DataFrame([feature_row]), fit=False)

            predicted: dict[str, float] = {}
            for target, model in self.models.items():
                val = float(model.predict(X_next)[0])
                predicted[target] = max(0.0, val)

            pollutant_values = {
                p: predicted.get(p, float(recent[p].dropna().iloc[-1]) if p in recent and recent[p].notna().any() else np.nan)
                for p in AQ_POLLUTANTS
            }
            calculated = calculate_aqi({k: v for k, v in pollutant_values.items() if pd.notna(v)})
            ml_target_aqi = predicted.get("target_aqi")
            predicted_aqi = calculated.get("aqi") or ml_target_aqi or 0.0
            category = calculated.get("category") if calculated.get("aqi") is not None else self._category_from_aqi(predicted_aqi)
            dominant = calculated.get("dominant_pollutant")

            row = {
                "date": str(next_date.date()),
                "predicted_aqi": round(float(predicted_aqi), 1),
                "ml_target_aqi": round(float(ml_target_aqi), 1) if ml_target_aqi is not None else None,
                "aqi_category": category,
                "dominant_pollutant": dominant,
                "pollutants": {p: round(float(v), 3) for p, v in pollutant_values.items() if pd.notna(v)},
            }
            row.update({DASHBOARD_AIR_ALIASES[p]: row["pollutants"][p] for p in row["pollutants"] if p in DASHBOARD_AIR_ALIASES})
            daily.append(row)

            append_row = {"date": next_date, "target_aqi": predicted_aqi, **pollutant_values}
            recent = pd.concat([recent, pd.DataFrame([append_row])], ignore_index=True).tail(30)
            current["date"] = next_date

        endpoint = daily[-1] if daily else {}
        result = {
            "city": city,
            "state": state,
            "horizon_days": horizon_days,
            "available": True,
            "training_info": self.training_info.as_dict(),
            "latest_observed_date": str(pd.Timestamp(city_hist.iloc[-1]["date"]).date()),
            "forecast_date": endpoint.get("date"),
            "predicted_aqi": endpoint.get("predicted_aqi"),
            "aqi_category": endpoint.get("aqi_category"),
            "dominant_pollutant": endpoint.get("dominant_pollutant"),
            "pollutants": endpoint.get("pollutants", {}),
            "daily": daily,
        }
        for alias in DASHBOARD_AIR_ALIASES.values():
            if alias in endpoint:
                result[alias] = endpoint.get(alias)
        return result

    def train_for_city(self, city: str, force: bool = False) -> bool:
        city_key = city.lower()
        if self.training_info.trained and self._trained_city == city_key and not force:
            return True

        try:
            features = load_air_daily_features(city=city)
            if features.empty:
                self.training_info = ForecastTrainingInfo(targets=self.target_columns, error=f"no daily history for {city}")
                return False

            features = features.sort_values(["city", "date"]).copy()
            for target in self.target_columns:
                if target not in features.columns:
                    features[target] = np.nan
                features[f"next_{target}"] = features.groupby("city")[target].shift(-1)

            train_df = features.dropna(subset=["next_target_aqi"]).copy()
            if len(train_df) < 30:
                self.training_info = ForecastTrainingInfo(
                    targets=self.target_columns,
                    error=f"not enough daily rows for {city}",
                    rows=int(len(train_df)),
                )
                return False

            self.feature_columns = self._build_feature_columns(train_df)
            self._prepare_features(train_df, fit=True)
            self.models = {}

            for target in self.target_columns:
                y_col = f"next_{target}"
                if y_col not in train_df.columns:
                    continue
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
            self.training_info = ForecastTrainingInfo(
                trained=bool(self.models.get("target_aqi")),
                rows=int(len(train_df)),
                cities=1,
                start_date=str(features["date"].min().date()),
                end_date=str(features["date"].max().date()),
                targets=sorted(self.models.keys()),
            )
            if not self.training_info.trained:
                self.training_info.error = f"AQI target model was not trained for {city}"
            return self.training_info.trained
        except Exception as exc:
            logger.exception("City daily AQI training failed")
            self.training_info = ForecastTrainingInfo(targets=self.target_columns, error=str(exc))
            return False

    def _build_feature_columns(self, df: pd.DataFrame) -> list[str]:
        base = [
            "target_aqi",
            *AQ_POLLUTANTS,
            "month",
            "day_of_year",
            "year",
        ]
        engineered = [
            c
            for c in df.columns
            if c.endswith("_lag_1")
            or c.endswith("_lag_7")
            or c.endswith("_roll_mean_7")
            or c.endswith("_roll_mean_30")
            or c.endswith("_exceeds_standard")
            or c.endswith("_was_clipped")
            or c.endswith("_cpcb_cap_applied")
            or c.endswith("_robust_outlier_flag")
        ]
        city_dummies = [c for c in pd.get_dummies(df["city"], prefix="city").columns]
        return sorted(set(base + engineered + city_dummies))

    def _prepare_features(self, df: pd.DataFrame, fit: bool) -> pd.DataFrame:
        work = df.copy()
        city_dummies = pd.get_dummies(work["city"], prefix="city") if "city" in work.columns else pd.DataFrame(index=work.index)
        work = pd.concat([work, city_dummies], axis=1)

        X = work.reindex(columns=self.feature_columns, fill_value=0).copy()
        for col in X.columns:
            if X[col].dtype == bool:
                X[col] = X[col].astype(int)
        X = X.apply(pd.to_numeric, errors="coerce")

        if fit:
            self.feature_medians = X.median(numeric_only=True).fillna(0)

        if self.feature_medians is not None:
            X = X.fillna(self.feature_medians)
        return X.fillna(0)

    def _make_future_feature_row(self, city: str, state: str, date: pd.Timestamp, recent: pd.DataFrame) -> dict[str, Any]:
        row: dict[str, Any] = {
            "city": city,
            "state": state,
            "date": date,
            "month": int(date.month),
            "day_of_year": int(date.dayofyear),
            "year": int(date.year),
        }
        for col in ["target_aqi", *AQ_POLLUTANTS]:
            series = recent[col].dropna() if col in recent else pd.Series(dtype=float)
            last = float(series.iloc[-1]) if not series.empty else 0.0
            row[col] = last
            row[f"{col}_lag_1"] = last
            row[f"{col}_lag_7"] = float(series.iloc[-7]) if len(series) >= 7 else last
            row[f"{col}_roll_mean_7"] = float(series.tail(7).mean()) if not series.empty else last
            row[f"{col}_roll_mean_30"] = float(series.tail(30).mean()) if not series.empty else last
        return row

    @staticmethod
    def _category_from_aqi(aqi: float) -> str:
        if aqi <= 50:
            return "Good"
        if aqi <= 100:
            return "Satisfactory"
        if aqi <= 200:
            return "Moderate"
        if aqi <= 300:
            return "Poor"
        if aqi <= 400:
            return "Very Poor"
        return "Severe"


_daily_aqi_forecaster: DailyAQIForecaster | None = None


def get_daily_aqi_forecaster() -> DailyAQIForecaster:
    global _daily_aqi_forecaster
    if _daily_aqi_forecaster is None:
        _daily_aqi_forecaster = DailyAQIForecaster()
    return _daily_aqi_forecaster
