# -----------------------------------------------------------------------------
# MAICRAS-India | weather_forecast_model.py
#
# City-specific weather trend forecaster trained from weather_daily_summary.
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


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")

WEATHER_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "precipitation",
    "rain",
    "pressure_msl",
    "cloud_cover",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
]

WEATHER_LABELS = {
    "temperature_2m": "Temperature",
    "relative_humidity_2m": "Humidity",
    "apparent_temperature": "Feels Like",
    "precipitation": "Precipitation",
    "rain": "Rain",
    "pressure_msl": "Pressure",
    "cloud_cover": "Cloud Cover",
    "wind_speed_10m": "Wind Speed",
    "wind_direction_10m": "Wind Direction",
    "wind_gusts_10m": "Wind Gusts",
}

WEATHER_CLASSIFICATION_SOURCES = {
    "heat": "IMD heat-wave criteria: plains heat-wave screening begins at >=40C; actual Tmax >=45C heat wave and >=47C severe heat wave.",
    "rainfall": "IMD rainfall categories: heavy 64.5-115.5 mm/day, very heavy 115.6-204.4 mm/day, extremely heavy >=204.5 mm/day.",
}


@dataclass
class WeatherTrainingInfo:
    trained: bool = False
    city: str | None = None
    rows: int = 0
    start_date: str | None = None
    end_date: str | None = None
    targets: list[str] | None = None
    source: str = "weather_daily_summary"
    model: str = "HistGradientBoostingRegressor recursive daily forecast"
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "trained": self.trained,
            "city": self.city,
            "rows": self.rows,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "targets": self.targets or [],
            "source": self.source,
            "model": self.model,
            "error": self.error,
        }


class DailyWeatherForecaster:
    def __init__(self, max_iter: int = 40, random_state: int = 42):
        self.max_iter = max_iter
        self.random_state = random_state
        self.models: dict[str, HistGradientBoostingRegressor] = {}
        self.feature_columns: list[str] = []
        self.feature_medians: pd.Series | None = None
        self.history: pd.DataFrame | None = None
        self._trained_city: str | None = None
        self.training_info = WeatherTrainingInfo(targets=WEATHER_VARIABLES)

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
        recent = city_hist[["date", *WEATHER_VARIABLES]].tail(30).copy()
        current = city_hist.iloc[-1].copy()
        daily: list[dict[str, Any]] = []

        for _ in range(max(1, int(horizon_days))):
            next_date = pd.Timestamp(current["date"]) + timedelta(days=1)
            feature_row = self._make_future_feature_row(city, next_date, recent)
            X_next = self._prepare_features(pd.DataFrame([feature_row]), fit=False)
            predicted = {
                target: max(0.0, float(model.predict(X_next)[0]))
                for target, model in self.models.items()
            }
            classification = classify_weather(predicted)
            daily.append(
                {
                    "date": str(next_date.date()),
                    "temperature_2m": round(predicted.get("temperature_2m", 0.0), 2),
                    "relative_humidity_2m": round(predicted.get("relative_humidity_2m", 0.0), 2),
                    "precipitation": round(predicted.get("precipitation", 0.0), 3),
                    "wind_speed_10m": round(predicted.get("wind_speed_10m", 0.0), 2),
                    "pressure_msl": round(predicted.get("pressure_msl", 0.0), 2),
                    "weather_risk": classification["overall_risk"],
                    "temperature_category": classification["temperature_category"],
                    "rainfall_category": classification["rainfall_category"],
                    "wind_category": classification["wind_category"],
                    "reasoning": classification["reasoning"],
                    "sources": WEATHER_CLASSIFICATION_SOURCES,
                    "variables": {k: round(v, 3) for k, v in predicted.items()},
                }
            )
            recent = pd.concat([recent, pd.DataFrame([{"date": next_date, **predicted}])], ignore_index=True).tail(30)
            current["date"] = next_date

        endpoint = daily[-1] if daily else {}
        return {
            "city": city,
            "horizon_days": horizon_days,
            "available": True,
            "training_info": self.training_info.as_dict(),
            "latest_observed_date": str(pd.Timestamp(city_hist.iloc[-1]["date"]).date()),
            "forecast_date": endpoint.get("date"),
            "temperature_2m": endpoint.get("temperature_2m"),
            "relative_humidity_2m": endpoint.get("relative_humidity_2m"),
            "precipitation": endpoint.get("precipitation"),
            "wind_speed_10m": endpoint.get("wind_speed_10m"),
            "pressure_msl": endpoint.get("pressure_msl"),
            "weather_risk": endpoint.get("weather_risk"),
            "temperature_category": endpoint.get("temperature_category"),
            "rainfall_category": endpoint.get("rainfall_category"),
            "wind_category": endpoint.get("wind_category"),
            "reasoning": endpoint.get("reasoning"),
            "sources": WEATHER_CLASSIFICATION_SOURCES,
            "daily": daily,
        }

    def train_for_city(self, city: str, force: bool = False) -> bool:
        city_key = city.lower()
        if self.training_info.trained and self._trained_city == city_key and not force:
            return True

        features = self._load_daily_features(city)
        if features.empty:
            self.training_info = WeatherTrainingInfo(city=city, targets=WEATHER_VARIABLES, error=f"no weather history for {city}")
            return False

        features = features.sort_values("date").copy()
        for target in WEATHER_VARIABLES:
            if target not in features.columns:
                features[target] = np.nan
            features[f"next_{target}"] = features[target].shift(-1)

        train_df = features.dropna(subset=["next_temperature_2m"]).copy()
        if len(train_df) < 30:
            self.training_info = WeatherTrainingInfo(
                city=city,
                targets=WEATHER_VARIABLES,
                rows=int(len(train_df)),
                error=f"not enough daily weather rows for {city}",
            )
            return False

        self.feature_columns = self._build_feature_columns(train_df)
        self._prepare_features(train_df, fit=True)
        self.models = {}

        for target in WEATHER_VARIABLES:
            y_col = f"next_{target}"
            target_df = train_df.dropna(subset=[y_col])
            if len(target_df) < 30:
                continue
            X_target = self._prepare_features(target_df, fit=False)
            y = target_df[y_col].astype(float)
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
        self.training_info = WeatherTrainingInfo(
            trained=bool(self.models.get("temperature_2m")),
            city=city,
            rows=int(len(train_df)),
            start_date=str(features["date"].min().date()),
            end_date=str(features["date"].max().date()),
            targets=sorted(self.models.keys()),
        )
        if not self.training_info.trained:
            self.training_info.error = f"weather model was not trained for {city}"
        return self.training_info.trained

    def _load_daily_features(self, city: str) -> pd.DataFrame:
        if not os.path.exists(DB_PATH):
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
                WHERE city = ? AND variable_id IN ({placeholders})
                ORDER BY date
                """,
                conn,
                params=[city, *WEATHER_VARIABLES],
            )
        if df.empty:
            return df
        wide = df.pivot_table(index=["city", "date"], columns="variable_id", values="daily_mean", aggfunc="first").reset_index()
        wide["date"] = pd.to_datetime(wide["date"])
        for variable in WEATHER_VARIABLES:
            if variable not in wide.columns:
                wide[variable] = np.nan
            wide[f"{variable}_lag_1"] = wide[variable].shift(1)
            wide[f"{variable}_lag_7"] = wide[variable].shift(7)
            wide[f"{variable}_roll_mean_7"] = wide[variable].rolling(7, min_periods=1).mean()
            wide[f"{variable}_roll_mean_30"] = wide[variable].rolling(30, min_periods=1).mean()
        wide["month"] = wide["date"].dt.month
        wide["day_of_year"] = wide["date"].dt.dayofyear
        wide["year"] = wide["date"].dt.year
        return wide

    def _build_feature_columns(self, df: pd.DataFrame) -> list[str]:
        base = [*WEATHER_VARIABLES, "month", "day_of_year", "year"]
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
        for variable in WEATHER_VARIABLES:
            series = recent[variable].dropna() if variable in recent else pd.Series(dtype=float)
            last = float(series.iloc[-1]) if not series.empty else 0.0
            row[variable] = last
            row[f"{variable}_lag_1"] = last
            row[f"{variable}_lag_7"] = float(series.iloc[-7]) if len(series) >= 7 else last
            row[f"{variable}_roll_mean_7"] = float(series.tail(7).mean()) if not series.empty else last
            row[f"{variable}_roll_mean_30"] = float(series.tail(30).mean()) if not series.empty else last
        return row


def classify_weather(values: dict[str, float]) -> dict[str, Any]:
    temp = values.get("temperature_2m", 0.0)
    humidity = values.get("relative_humidity_2m", 0.0)
    precip = values.get("precipitation", 0.0)
    wind = values.get("wind_speed_10m", 0.0)

    if temp >= 47:
        temp_category = "Severe Heat Wave"
    elif temp >= 45:
        temp_category = "Heat Wave"
    elif temp >= 40:
        temp_category = "Heat Stress Watch"
    elif temp >= 35:
        temp_category = "Hot"
    elif temp <= 10:
        temp_category = "Cold Stress Watch"
    else:
        temp_category = "Normal"

    if precip >= 204.5:
        rainfall_category = "Extremely Heavy Rainfall"
    elif precip >= 115.6:
        rainfall_category = "Very Heavy Rainfall"
    elif precip >= 64.5:
        rainfall_category = "Heavy Rainfall"
    elif precip >= 15.6:
        rainfall_category = "Moderate Rainfall"
    elif precip >= 2.5:
        rainfall_category = "Light Rainfall"
    elif precip > 0:
        rainfall_category = "Very Light Rainfall"
    else:
        rainfall_category = "No Rain"

    if wind >= 50:
        wind_category = "Strong Surface Wind"
    elif wind >= 30:
        wind_category = "Windy"
    elif wind >= 15:
        wind_category = "Breezy"
    else:
        wind_category = "Calm/Light Wind"

    high_flags = {
        "Severe Heat Wave",
        "Heat Wave",
        "Extremely Heavy Rainfall",
        "Very Heavy Rainfall",
        "Strong Surface Wind",
    }
    elevated_flags = {
        "Heat Stress Watch",
        "Hot",
        "Heavy Rainfall",
        "Moderate Rainfall",
        "Windy",
    }
    categories = {temp_category, rainfall_category, wind_category}
    if categories & high_flags:
        overall = "High"
    elif categories & elevated_flags or humidity >= 85:
        overall = "Elevated"
    else:
        overall = "Managed"

    reasons = [
        f"Temperature is classified as {temp_category} at {temp:.1f}C.",
        f"Rainfall is classified as {rainfall_category} at {precip:.1f} mm/day.",
        f"Wind is classified as {wind_category} at {wind:.1f} km/h.",
    ]
    if humidity >= 85:
        reasons.append(f"Humidity is high at {humidity:.1f}%, increasing heat discomfort and reducing evaporative cooling.")

    return {
        "overall_risk": overall,
        "temperature_category": temp_category,
        "rainfall_category": rainfall_category,
        "wind_category": wind_category,
        "reasoning": " ".join(reasons),
    }


def classify_weather_risk(values: dict[str, float]) -> str:
    return classify_weather(values)["overall_risk"]


_daily_weather_forecaster: DailyWeatherForecaster | None = None


def get_daily_weather_forecaster() -> DailyWeatherForecaster:
    global _daily_weather_forecaster
    if _daily_weather_forecaster is None:
        _daily_weather_forecaster = DailyWeatherForecaster()
    return _daily_weather_forecaster
