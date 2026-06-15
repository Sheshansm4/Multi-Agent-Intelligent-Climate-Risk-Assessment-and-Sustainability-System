# -----------------------------------------------------------------------------
# MAICRAS-India | ghg_forecast_model.py
#
# City-specific monthly GHG forecaster trained from Climate TRACE city timeseries.
# -----------------------------------------------------------------------------

from __future__ import annotations

from dataclasses import dataclass
import os
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")

from sklearn.ensemble import HistGradientBoostingRegressor


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")


@dataclass
class GHGTrainingInfo:
    trained: bool = False
    city: str | None = None
    rows: int = 0
    start_date: str | None = None
    end_date: str | None = None
    source: str = "city_ghg_timeseries"
    model: str = "HistGradientBoostingRegressor recursive monthly forecast"
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "trained": self.trained,
            "city": self.city,
            "rows": self.rows,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "source": self.source,
            "model": self.model,
            "error": self.error,
        }


class MonthlyGHGForecaster:
    def __init__(self, max_iter: int = 80, random_state: int = 42):
        self.max_iter = max_iter
        self.random_state = random_state
        self.model: HistGradientBoostingRegressor | None = None
        self.feature_columns: list[str] = []
        self.feature_medians: pd.Series | None = None
        self.history: pd.DataFrame | None = None
        self._trained_city: str | None = None
        self.training_info = GHGTrainingInfo()

    def forecast_city(self, city: str, horizon_days: int = 90) -> dict[str, Any]:
        if not self.train_for_city(city):
            return {
                "city": city,
                "horizon_days": horizon_days,
                "available": False,
                "training_info": self.training_info.as_dict(),
                "monthly": [],
            }

        assert self.history is not None
        assert self.model is not None
        months = max(1, int(np.ceil(horizon_days / 30)))
        recent = self.history.sort_values("date").tail(24).copy()
        rows: list[dict[str, Any]] = []

        for _ in range(months):
            next_date = pd.Timestamp(recent.iloc[-1]["date"]) + pd.DateOffset(months=1)
            feature_row = self._future_feature_row(next_date, recent)
            X_next = self._prepare_features(pd.DataFrame([feature_row]), fit=False)
            predicted = max(0.0, float(self.model.predict(X_next)[0]))
            rows.append(
                {
                    "date": str(next_date.date()),
                    "inventory_year": int(next_date.year),
                    "month": int(next_date.month),
                    "predicted_emissions_ton": round(predicted, 3),
                }
            )
            recent = pd.concat(
                [
                    recent,
                    pd.DataFrame(
                        [
                            {
                                "date": next_date,
                                "inventory_year": next_date.year,
                                "month": next_date.month,
                                "emissions_ton": predicted,
                            }
                        ]
                    ),
                ],
                ignore_index=True,
            ).tail(24)

        endpoint = rows[-1] if rows else {}
        latest = self.history.sort_values("date").iloc[-1]
        return {
            "city": city,
            "horizon_days": horizon_days,
            "available": True,
            "training_info": self.training_info.as_dict(),
            "latest_observed_date": str(pd.Timestamp(latest["date"]).date()),
            "latest_observed_emissions_ton": round(float(latest["emissions_ton"]), 3),
            "forecast_date": endpoint.get("date"),
            "predicted_emissions_ton": endpoint.get("predicted_emissions_ton"),
            "monthly": rows,
        }

    def train_for_city(self, city: str, force: bool = False) -> bool:
        city_key = city.lower()
        if self.training_info.trained and self._trained_city == city_key and not force:
            return True

        features = self._load_features(city)
        if features.empty:
            self.training_info = GHGTrainingInfo(city=city, error=f"no GHG timeseries for {city}")
            return False
        features = self._add_features(features)
        train_df = features.dropna(subset=["next_emissions_ton"]).copy()
        if len(train_df) < 24:
            self.training_info = GHGTrainingInfo(city=city, rows=int(len(train_df)), error=f"not enough monthly GHG rows for {city}")
            return False

        self.feature_columns = [
            "emissions_ton",
            "lag_1",
            "lag_3",
            "lag_12",
            "roll_mean_3",
            "roll_mean_12",
            "month",
            "year",
        ]
        X = self._prepare_features(train_df, fit=True)
        y = train_df["next_emissions_ton"].astype(float).clip(lower=0)
        self.model = HistGradientBoostingRegressor(
            max_iter=self.max_iter,
            max_leaf_nodes=15,
            min_samples_leaf=8,
            l2_regularization=0.05,
            random_state=self.random_state,
        )
        self.model.fit(X, y)
        self.history = features
        self._trained_city = city_key
        self.training_info = GHGTrainingInfo(
            trained=True,
            city=city,
            rows=int(len(train_df)),
            start_date=str(features["date"].min().date()),
            end_date=str(features["date"].max().date()),
        )
        return True

    def _load_features(self, city: str) -> pd.DataFrame:
        if not os.path.exists(DB_PATH):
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
                WHERE city = ?
                GROUP BY city, inventory_year, month
                ORDER BY inventory_year, month
                """,
                conn,
                params=(city,),
            )
        if df.empty:
            return df
        df["date"] = pd.to_datetime(
            df["inventory_year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
            errors="coerce",
        )
        return df.dropna(subset=["date"]).sort_values("date")

    def _add_features(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.sort_values("date").copy()
        out["year"] = out["date"].dt.year
        out["month"] = out["date"].dt.month
        out["lag_1"] = out["emissions_ton"].shift(1)
        out["lag_3"] = out["emissions_ton"].shift(3)
        out["lag_12"] = out["emissions_ton"].shift(12)
        out["roll_mean_3"] = out["emissions_ton"].rolling(3, min_periods=1).mean()
        out["roll_mean_12"] = out["emissions_ton"].rolling(12, min_periods=1).mean()
        out["next_emissions_ton"] = out["emissions_ton"].shift(-1)
        return out

    def _future_feature_row(self, date: pd.Timestamp, recent: pd.DataFrame) -> dict[str, Any]:
        emissions = recent["emissions_ton"].astype(float)
        return {
            "emissions_ton": float(emissions.iloc[-1]),
            "lag_1": float(emissions.iloc[-1]),
            "lag_3": float(emissions.iloc[-3]) if len(emissions) >= 3 else float(emissions.iloc[-1]),
            "lag_12": float(emissions.iloc[-12]) if len(emissions) >= 12 else float(emissions.iloc[0]),
            "roll_mean_3": float(emissions.tail(3).mean()),
            "roll_mean_12": float(emissions.tail(12).mean()),
            "month": int(date.month),
            "year": int(date.year),
        }

    def _prepare_features(self, df: pd.DataFrame, fit: bool) -> pd.DataFrame:
        X = df.reindex(columns=self.feature_columns, fill_value=0).copy()
        X = X.apply(pd.to_numeric, errors="coerce")
        if fit:
            self.feature_medians = X.median(numeric_only=True).fillna(0)
        if self.feature_medians is not None:
            X = X.fillna(self.feature_medians)
        return X.fillna(0)


_monthly_ghg_forecaster: MonthlyGHGForecaster | None = None


def get_monthly_ghg_forecaster() -> MonthlyGHGForecaster:
    global _monthly_ghg_forecaster
    if _monthly_ghg_forecaster is None:
        _monthly_ghg_forecaster = MonthlyGHGForecaster()
    return _monthly_ghg_forecaster
