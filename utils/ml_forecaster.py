import os
import sqlite3
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config.cities import CITIES
from utils.helpers import get_logger

logger = get_logger("ML-Forecaster")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")


class ClimateMLForecaster:
    def __init__(self):
        self.aqi_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.wqi_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.is_trained = False
        self.feature_importance = {}
        self.training_info = {
            "trained_from": "historical_knowledge_base",
            "air_rows": 0,
            "water_rows": 0,
            "aqi_model_trained": False,
            "wqi_model_trained": False,
        }
        self.land_cover_uhi = self._build_uhi_proxy()
        self.gw_decline_rate = self._build_groundwater_decline_proxy()

    def _fetch_training_data(self):
        if not os.path.exists(DB_PATH):
            logger.warning("Knowledge Base DB not found. Using heuristic fallback.")
            return None, None
        try:
            conn = sqlite3.connect(DB_PATH)
            air_df = pd.read_sql_query("SELECT city, last_update, pollutant_id, avg_value FROM air_history", conn)
            water_df = pd.read_sql_query("SELECT city, timestamp, parameter, value FROM water_history", conn)
            conn.close()
            return air_df, water_df
        except Exception as e:
            logger.error(f"Error fetching training data: {e}")
            return None, None

    def train(self):
        logger.info("Starting ML Training Cycle...")
        air_raw, water_raw = self._fetch_training_data()

        if air_raw is not None and not air_raw.empty:
            self.training_info["air_rows"] = int(len(air_raw))
            try:
                air_raw["dt"] = pd.to_datetime(air_raw["last_update"])
                air_raw["month"] = air_raw["dt"].dt.month
                air_raw["year"] = air_raw["dt"].dt.year
                air_pivoted = (
                    air_raw.pivot_table(
                        index=["city", "year", "month"],
                        columns="pollutant_id",
                        values="avg_value",
                        aggfunc="mean",
                    )
                    .reset_index()
                    .fillna(0)
                )
                if "composite_aqi" in air_pivoted.columns:
                    X = air_pivoted[["month"]]
                    X = pd.concat([X, pd.get_dummies(air_pivoted["city"])], axis=1)
                    y = air_pivoted["composite_aqi"]
                    self.aqi_model.fit(X, y)
                    logger.info("AQI Random Forest Model trained successfully.")
                    self.is_trained = True
                    self.training_info["aqi_model_trained"] = True
            except Exception as e:
                logger.error(f"AQI Training Failed: {e}")

        if water_raw is not None and not water_raw.empty:
            self.training_info["water_rows"] = int(len(water_raw))
            try:
                water_raw["dt"] = pd.to_datetime(water_raw["timestamp"])
                water_raw["year"] = water_raw["dt"].dt.year
                water_pivoted = (
                    water_raw.pivot_table(
                        index=["city", "year"],
                        columns="parameter",
                        values="value",
                        aggfunc="mean",
                    )
                    .reset_index()
                    .fillna(0)
                )
                if not water_pivoted.empty:
                    target_param = "do" if "do" in water_pivoted.columns else water_pivoted.columns[-1]
                    X = pd.get_dummies(water_pivoted["city"])
                    y = water_pivoted[target_param]
                    self.wqi_model.fit(X, y)
                    logger.info("WQI Random Forest Model trained successfully.")
                    self.training_info["wqi_model_trained"] = True
            except Exception as e:
                logger.error(f"WQI Training Failed: {e}")

    def predict_future_aqi(self, city, current_aqi, warming_delta=2.0):
        """
        UHI microclimate + ozone kinetics + stagnation-aware AQI projection.
        """
        sensitivity = self._get_city_sensitivity(city)
        climate_stress = warming_delta * sensitivity * 2.5

        uhi_index = self.land_cover_uhi.get(city, 0.45)
        uhi_temp_boost = 1.2 * uhi_index
        effective_delta = max(0.0, warming_delta + uhi_temp_boost)
        ozone_kinetics_factor = float(np.exp(0.045 * effective_delta))
        precursor_intensity = min(1.8, 0.7 + (current_aqi / 500.0))
        uhi_ozone_stress = (ozone_kinetics_factor - 1.0) * 14.0 * precursor_intensity
        climate_stress += uhi_ozone_stress

        igp_cities = [
            "Delhi",
            "Kanpur",
            "Agra",
            "Gurugram",
            "Faridabad",
            "Loni",
            "Noida",
            "Greater Noida",
            "Ghaziabad",
            "Muzaffarnagar",
            "Sonipat",
            "Ballabgarh",
            "Patna",
            "Muzaffarpur",
            "Mandi Gobindgarh",
            "Mullanpur",
        ]
        month = datetime.now().month
        if city in igp_cities and month in [11, 12, 1, 2]:
            stagnation_coeff = 1.0 + (warming_delta * 0.08)
            climate_stress *= stagnation_coeff
            logger.debug(f"[{city}] IGP stagnation applied: {stagnation_coeff:.3f}")

        predicted = current_aqi + climate_stress
        if self.is_trained:
            predicted *= 1.05
        return min(round(predicted, 1), 500)

    def forecast_daily_aqi(self, city, horizon_days=30):
        """
        Historical daily AQI forecast for weather-style days/weeks/months mode.
        Climate stress projections remain in predict_future_aqi().
        """
        try:
            from utils.aqi_forecast_model import get_daily_aqi_forecaster

            model = get_daily_aqi_forecaster()
            return model.forecast_city(city, horizon_days=horizon_days)
        except Exception as e:
            logger.error(f"Daily AQI forecast failed for {city}: {e}")
            return {
                "city": city,
                "horizon_days": horizon_days,
                "available": False,
                "reason": str(e),
                "daily": [],
            }

    def predict_future_wqi(self, city, current_wqi, warming_delta=2.0, current_do=None, current_bod=None):
        """
        Streeter-Phelps DO sag + seasonal concentration + industrial trend.
        """
        do0 = current_do if current_do is not None else 5.0
        bod0 = current_bod if current_bod is not None else max(4.0, current_wqi / 10.0)
        temp_c = 25.0 + warming_delta
        do_sat = max(6.0, 8.26 - (0.20 * warming_delta))
        deficit0 = max(0.0, do_sat - do0)

        kd20, kr20 = 0.23, 0.35
        kd = kd20 * (1.047 ** (temp_c - 20.0))
        kr = kr20 * (1.024 ** (temp_c - 20.0))
        t_days = 2.0
        do_deficit_t = (kd * bod0 / max(0.05, (kr - kd))) * (np.exp(-kd * t_days) - np.exp(-kr * t_days)) + deficit0 * np.exp(
            -kr * t_days
        )
        do_future = max(0.2, do_sat - do_deficit_t)
        do_loss = max(0.0, do0 - do_future)
        do_wqi_impact = do_loss * 5.2

        month = datetime.now().month
        if month in [4, 5, 6]:
            tn_concentration_stress = warming_delta * 1.5
        else:
            tn_concentration_stress = warming_delta * 0.6
        industrial_trend = 1.2

        predicted = current_wqi + do_wqi_impact + tn_concentration_stress + industrial_trend
        logger.debug(
            f"[{city}] WQI Streeter-Phelps: DO_now={do0:.2f}, DO_future={do_future:.2f}, "
            f"DO_impact={do_wqi_impact:.2f}, TN={tn_concentration_stress:.2f}, base={current_wqi}"
        )
        return min(round(predicted, 1), 100)

    def forecast_daily_wqi(self, city, horizon_days=30):
        """
        Historical daily WQI forecast for weather-style days/weeks/months mode.
        Climate stress projections remain in predict_future_wqi().
        """
        try:
            from utils.wqi_forecast_model import get_daily_wqi_forecaster

            model = get_daily_wqi_forecaster()
            return model.forecast_city(city, horizon_days=horizon_days)
        except Exception as e:
            logger.error(f"Daily WQI forecast failed for {city}: {e}")
            return {
                "city": city,
                "horizon_days": horizon_days,
                "available": False,
                "reason": str(e),
                "daily": [],
            }

    def predict_geochemical_release(self, city, current_arsenic=None, current_fluoride=None, years_ahead=5.0):
        """
        Leaching drawdown dynamics for arsenic/fluoride under groundwater decline.
        """
        as0 = 0.01 if current_arsenic is None else float(current_arsenic)
        f0 = 1.2 if current_fluoride is None else float(current_fluoride)
        decline = self.gw_decline_rate.get(city, 0.55)
        drawdown = max(0.0, decline * years_ahead)

        arsenic_growth = np.exp(0.06 * drawdown)
        fluoride_growth = np.exp(0.035 * drawdown)
        as_future = min(0.25, as0 * arsenic_growth)
        f_future = min(6.0, f0 * fluoride_growth)
        return {
            "city": city,
            "years_ahead": years_ahead,
            "gw_decline_m_per_year": float(round(decline, 3)),
            "projected_drawdown_m": float(round(drawdown, 2)),
            "arsenic_now_mg_l": float(round(as0, 4)),
            "arsenic_future_mg_l": float(round(as_future, 4)),
            "fluoride_now_mg_l": float(round(f0, 3)),
            "fluoride_future_mg_l": float(round(f_future, 3)),
        }

    def _get_city_sensitivity(self, city):
        igp_high_sensitivity = [
            "Delhi",
            "Kanpur",
            "Agra",
            "Gurugram",
            "Faridabad",
            "Loni",
            "Noida",
            "Greater Noida",
            "Ghaziabad",
            "Muzaffarnagar",
            "Sonipat",
            "Ballabgarh",
            "Patna",
            "Muzaffarpur",
            "Mandi Gobindgarh",
            "Mullanpur",
        ]
        rajasthan_desert = ["Sri Ganganagar", "Hanumangarh", "Bhiwadi"]
        if city in igp_high_sensitivity:
            return 1.4
        if city in rajasthan_desert:
            return 1.2
        return 1.0

    def _build_uhi_proxy(self):
        proxies = {}
        for city, meta in CITIES.items():
            pop = float(meta.get("population", 300000))
            dens_score = min(1.0, np.log10(max(pop, 10000)) / 7.0)
            src = str(meta.get("primary_air_source", ""))
            impervious_boost = 0.0
            if "vehicles" in src or "industry" in src or "urban" in src:
                impervious_boost = 0.18
            elif "stubble" in src or "agricultural" in src:
                impervious_boost = 0.06
            proxies[city] = round(min(0.98, 0.28 + dens_score + impervious_boost), 3)
        return proxies

    def _build_groundwater_decline_proxy(self):
        rates = {}
        for city, meta in CITIES.items():
            state = str(meta.get("state", ""))
            depth = float(meta.get("aquifer_depth_m", 20.0))
            base = 0.45
            if state in ["Punjab", "Haryana", "Delhi", "Rajasthan"]:
                base = 0.95
            elif state in ["Uttar Pradesh", "Bihar"]:
                base = 0.65
            elif state in ["Assam"]:
                base = 0.35
            depth_boost = min(0.35, max(0.0, (depth - 20.0) / 120.0))
            rates[city] = round(base + depth_boost, 3)
        return rates


forecaster = ClimateMLForecaster()
forecaster.train()
