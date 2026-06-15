from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import json
import math
import os
import sqlite3
from typing import Any

import pandas as pd
import requests

from config.cities import CITIES
from utils.helpers import calculate_aqi, get_logger
from utils.aqi_forecast_model import get_daily_aqi_forecaster
from utils.weather_forecast_model import classify_weather, get_daily_weather_forecaster
from utils.ghg_forecast_model import get_monthly_ghg_forecaster


logger = get_logger("DashboardAgentPipeline")

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT_DIR, "knowledge_base", "knowledge_base.db")
DASHBOARD_READY_PATH = os.path.join(ROOT_DIR, "artifacts", "dashboard_ready.json")

AIR_POLLUTANT_MAP = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
    "carbon_monoxide": "co",
    "ammonia": "nh3",
}

GHG_GWP100 = {
    "co2": 1.0,
    "ch4": 28.0,
    "n2o": 265.0,
}

APPROVED_SOURCES = {
    "aqi": [
        {
            "name": "Open-Meteo Air Quality API",
            "use": "Realtime and historical city air pollutant features where available.",
            "url": "https://open-meteo.com/en/docs/air-quality-api",
        },
        {
            "name": "CPCB National AQI method",
            "use": "AQI sub-index calculation, dominant pollutant, and AQI category grounding.",
            "url": "https://cpcb.nic.in/National-Air-Quality-Index/",
        },
    ],
    "weather": [
        {
            "name": "Open-Meteo Weather APIs",
            "use": "Realtime and historical temperature, humidity, rainfall, wind, and pressure.",
            "url": "https://open-meteo.com/en/docs",
        },
        {
            "name": "IMD threshold guidance",
            "use": "Heat-wave and rainfall-risk style classification rules.",
            "url": "https://mausam.imd.gov.in/responsive/heatwave_guidance.php",
        },
    ],
    "ghg": [
        {
            "name": "Climate TRACE",
            "use": "City/inventory-area sectoral greenhouse-gas inventory and timeseries.",
            "url": "https://climatetrace.org/data",
        },
        {
            "name": "EDGAR",
            "use": "Reference pattern for substance/sector GHG charting and national GHG framing.",
            "url": "https://edgar.jrc.ec.europa.eu/",
        },
    ],
    "risk_mitigation": [
        {
            "name": "IPCC AR6",
            "use": "Climate-risk and greenhouse-gas forcing basis.",
            "url": "https://www.ipcc.ch/report/sixth-assessment-report-cycle/",
        },
        {
            "name": "India climate reporting and NAPCC/NCAP policy context",
            "use": "Grounded national mitigation and adaptation framing.",
            "url": "https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1810566",
        },
    ],
}

AGENT_CONTRACTS = {
    "AQIDashboardAgent": {
        "goal": "Provide current, past, and forecast air-quality analytics for dashboard AQI sections.",
        "inputs": ["air_daily_clean", "air_daily_summary", "AQI ML model", "optional realtime Open-Meteo AQ layer"],
        "actions": [
            "Fetch selected-city realtime Open-Meteo AQI pollutants when requested.",
            "Fallback to latest clean pollutant features from the database.",
            "Calculate CPCB-style AQI and dominant pollutant.",
            "Attach ML forecast for days/weeks/months selected in the dashboard.",
            "Return only AQI pollutants; greenhouse gases are not mixed into the AQI schema.",
        ],
        "dashboard_sections": ["National Overview AQI hero/cards/ranking", "Climate Mode AQI trend"],
    },
    "WeatherDashboardAgent": {
        "goal": "Provide Weather Mode analytics from temperature, humidity, precipitation, wind, and pressure.",
        "inputs": ["weather_daily_summary", "weather_history", "Weather ML model", "optional realtime Open-Meteo weather layer"],
        "actions": [
            "Fetch selected-city realtime Open-Meteo weather when requested.",
            "Fallback to latest weather indicators from the database.",
            "Classify heat, rainfall, wind, and overall weather risk.",
            "Forecast future weather values for the selected horizon.",
            "Package current, past, and future trends for Gemini reasoning.",
        ],
        "dashboard_sections": ["National Overview weather block", "Weather Mode"],
    },
    "GHGDashboardAgent": {
        "goal": "Provide Climate Mode greenhouse-gas inventory analytics with EDGAR-style substance/sector views.",
        "inputs": ["city_ghg_inventory", "city_ghg_timeseries", "GHG ML model", "Climate TRACE/EDGAR metadata"],
        "actions": [
            "Read latest city/inventory-area CO2, CH4, N2O, and CO2e rows.",
            "Hide gases or sectors with no non-zero data.",
            "Convert to CO2e only for comparison charts while preserving native gas totals.",
            "Forecast monthly GHG emissions from historical timeseries.",
        ],
        "dashboard_sections": ["National Overview GHG explorer/ranking/cards", "Climate Mode GHG trend"],
    },
    "RiskClassificationAgent": {
        "goal": "Convert values and forecasts into deterministic risk labels before Gemini sees them.",
        "inputs": ["AQI categories", "weather risk categories", "GHG pressure score/category"],
        "actions": [
            "Classify AQI, weather, and GHG independently.",
            "Identify the dominant current and forecast risk drivers.",
            "Mark overall priority without relying on LLM guesses.",
        ],
        "dashboard_sections": ["Weather Mode risks", "Climate Mode risks", "Overview confidence captions"],
    },
    "MitigationPlanningAgent": {
        "goal": "Map dominant AQI, weather, and GHG drivers to sector-specific sustainability actions.",
        "inputs": ["dominant pollutant", "weather categories", "top GHG gas/sector", "approved policy/evidence sources"],
        "actions": [
            "Recommend targeted actions rather than generic advice.",
            "Keep AQI/weather/GHG mitigations separate enough for explainability.",
            "Attach source names so Gemini can cite the basis of the action.",
        ],
        "dashboard_sections": ["Weather mitigations", "Climate mitigations", "Sectoral Mitigations"],
    },
    "EvidenceRAGAgent": {
        "goal": "Attach grounded source context from APIs, local PDF RAG, and official climate documents.",
        "inputs": ["local knowledge base", "approved official web/source registry"],
        "actions": [
            "Provide source metadata for each dashboard reasoning packet.",
            "Keep unsupported claims out of the Gemini prompt.",
            "Use WQI/water evidence only in backend, not visible dashboard pages for the current scope.",
        ],
        "dashboard_sections": ["Gemini reasoning evidence/source notes"],
    },
    "DashboardOrchestratorAgent": {
        "goal": "Assemble the specialist outputs into the exact AQI + Weather + GHG packet consumed by the dashboard.",
        "inputs": ["AQI packet", "Weather packet", "GHG packet", "risk packet", "mitigation packet", "evidence packet"],
        "actions": [
            "Build one validated JSON payload per city and horizon.",
            "Exclude WQI from visible dashboard outputs.",
            "Store artifacts/dashboard_ready.json for fast UI rendering and auditability.",
        ],
        "dashboard_sections": ["All dashboard pages"],
    },
}


@dataclass
class AgentResult:
    agent: str
    goal: str
    source_tables: list[str]
    status: str
    output: dict[str, Any]
    warnings: list[str]


def _now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _safe_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        value = float(value)
        if math.isnan(value):
            return None
        return value
    except (TypeError, ValueError):
        return None


def _latest_hour_index(times: list[str]) -> int:
    if not times:
        return -1
    now_local = datetime.now().replace(tzinfo=None)
    idx = len(times) - 1
    for i, ts in enumerate(times):
        try:
            if datetime.fromisoformat(ts) <= now_local:
                idx = i
            else:
                break
        except ValueError:
            continue
    return idx


def _latest_hourly_value(hourly: dict, key: str, idx: int) -> float | None:
    values = hourly.get(key, [])
    if idx < 0 or idx >= len(values):
        return None
    return _safe_float(values[idx])


def _category_rank(label: str | None) -> int:
    order = {
        "good": 0,
        "satisfactory": 0,
        "managed": 0,
        "normal": 0,
        "moderate": 1,
        "elevated": 2,
        "poor": 2,
        "high": 3,
        "unhealthy": 3,
        "very poor": 3,
        "critical": 4,
        "severe": 4,
        "hazardous": 5,
        "severe+": 5,
    }
    return order.get(str(label or "").strip().lower(), 1)


def _overall_priority(aqi_category: str | None, weather_risk: str | None, ghg_category: str | None) -> str:
    peak = max(_category_rank(aqi_category), _category_rank(weather_risk), _category_rank(ghg_category))
    if peak >= 4:
        return "Critical"
    if peak >= 3:
        return "High"
    if peak >= 2:
        return "Elevated"
    return "Managed"


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return bool(row)


def _latest_city_date(conn: sqlite3.Connection, table: str, city: str) -> str | None:
    if not _table_exists(conn, table):
        return None
    row = conn.execute(f"SELECT MAX(date) FROM {table} WHERE city=?", (city,)).fetchone()
    return row[0] if row and row[0] else None


class AQIDashboardAgent:
    def run(
        self,
        city: str,
        horizon_days: int,
        include_forecast: bool = True,
        include_realtime: bool = False,
    ) -> AgentResult:
        warnings: list[str] = []
        latest = self._realtime_air_packet(city) if include_realtime else None
        if not latest:
            latest = self._latest_air_packet(city)
        if not latest:
            warnings.append("No clean AQI daily rows found for city.")
            latest = {"pollutants": {}, "aqi": None, "category": "Insufficient Data", "dominant_pollutant": None}

        if include_forecast:
            try:
                forecast = get_daily_aqi_forecaster().forecast_city(city, horizon_days)
            except Exception as exc:
                logger.warning("AQI forecast failed for %s: %s", city, exc)
                forecast = {"available": False, "error": str(exc), "daily": []}
                warnings.append(f"AQI forecast unavailable: {exc}")
        else:
            forecast = {
                "available": False,
                "reason": "Forecast deferred for fast all-city artifact; dashboard selected-city model runs on demand.",
                "daily": [],
            }

        output = {
            "current": latest,
            "forecast": forecast,
            "classification": {
                "current_category": latest.get("category"),
                "forecast_category": forecast.get("aqi_category"),
                "dominant_pollutant": forecast.get("dominant_pollutant") or latest.get("dominant_pollutant"),
            },
            "sources": APPROVED_SOURCES["aqi"],
        }
        return AgentResult(
            "AQIDashboardAgent",
            AGENT_CONTRACTS["AQIDashboardAgent"]["goal"],
            ["air_daily_clean", "air_daily_summary"],
            "ok" if latest.get("aqi") is not None else "partial",
            output,
            warnings,
        )

    def _realtime_air_packet(self, city: str) -> dict[str, Any] | None:
        meta = CITIES.get(city, {})
        lat, lon = meta.get("lat"), meta.get("lon")
        if lat is None or lon is None:
            return None
        try:
            response = requests.get(
                "https://air-quality-api.open-meteo.com/v1/air-quality",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide,ammonia",
                    "timezone": "auto",
                },
                timeout=12,
            )
            response.raise_for_status()
            hourly = response.json().get("hourly", {})
            times = hourly.get("time", [])
            idx = _latest_hour_index(times)
            if idx < 0:
                return None
            pollutants = {
                "pm25": _latest_hourly_value(hourly, "pm2_5", idx),
                "pm10": _latest_hourly_value(hourly, "pm10", idx),
                "no2": _latest_hourly_value(hourly, "nitrogen_dioxide", idx),
                "so2": _latest_hourly_value(hourly, "sulphur_dioxide", idx),
                "o3": _latest_hourly_value(hourly, "ozone", idx),
                "co": _latest_hourly_value(hourly, "carbon_monoxide", idx),
                "nh3": _latest_hourly_value(hourly, "ammonia", idx),
            }
            pollutants = {k: round(v, 3) for k, v in pollutants.items() if v is not None}
            if not pollutants:
                return None
            aqi_calc = calculate_aqi(pollutants)
            return {
                "city": city,
                "state": meta.get("state"),
                "date": times[idx],
                "source": "Open-Meteo Air Quality API",
                "is_realtime": True,
                "pollutants": pollutants,
                "aqi": aqi_calc.get("aqi"),
                "category": aqi_calc.get("category"),
                "dominant_pollutant": aqi_calc.get("dominant_pollutant"),
                "sub_indices": aqi_calc.get("sub_indices", {}),
            }
        except Exception as exc:
            logger.warning("Realtime AQI fetch failed for %s: %s", city, exc)
            return None

    def _latest_air_packet(self, city: str) -> dict[str, Any] | None:
        with _connect() as conn:
            table = "air_daily_clean" if _table_exists(conn, "air_daily_clean") else "air_daily_summary"
            latest_date = _latest_city_date(conn, table, city)
            if not latest_date:
                return None
            if table == "air_daily_clean":
                rows = conn.execute(
                    """
                    SELECT pollutant_id, clean_daily_mean, unit, source, state
                    FROM air_daily_clean
                    WHERE city=? AND date=? AND pollutant_id IN ({})
                    """.format(",".join("?" for _ in AIR_POLLUTANT_MAP)),
                    (city, latest_date, *AIR_POLLUTANT_MAP.keys()),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT pollutant_id, daily_mean, unit, source, state
                    FROM air_daily_summary
                    WHERE city=? AND date=? AND pollutant_id IN ({})
                    """.format(",".join("?" for _ in AIR_POLLUTANT_MAP)),
                    (city, latest_date, *AIR_POLLUTANT_MAP.keys()),
                ).fetchall()

        pollutants = {
            AIR_POLLUTANT_MAP[pollutant_id]: round(value, 3)
            for pollutant_id, value, *_ in rows
            if _safe_float(value) is not None and pollutant_id in AIR_POLLUTANT_MAP
        }
        aqi_calc = calculate_aqi(pollutants)
        source = rows[0][3] if rows else table
        state = rows[0][4] if rows else CITIES.get(city, {}).get("state")
        return {
            "city": city,
            "state": state,
            "date": latest_date,
            "source": source,
            "is_realtime": False,
            "pollutants": pollutants,
            "aqi": aqi_calc.get("aqi"),
            "category": aqi_calc.get("category"),
            "dominant_pollutant": aqi_calc.get("dominant_pollutant"),
            "sub_indices": aqi_calc.get("sub_indices", {}),
        }


class WeatherDashboardAgent:
    def run(
        self,
        city: str,
        horizon_days: int,
        include_forecast: bool = True,
        include_realtime: bool = False,
    ) -> AgentResult:
        warnings: list[str] = []
        current = self._realtime_weather_packet(city) if include_realtime else None
        if not current:
            current = self._latest_weather_packet(city)
        if not current:
            warnings.append("No weather_daily_summary rows found for city.")
            current = {"variables": {}, "classification": {"overall_risk": "Unavailable"}}

        if include_forecast:
            try:
                forecast = get_daily_weather_forecaster().forecast_city(city, horizon_days)
            except Exception as exc:
                logger.warning("Weather forecast failed for %s: %s", city, exc)
                forecast = {"available": False, "error": str(exc), "daily": []}
                warnings.append(f"Weather forecast unavailable: {exc}")
        else:
            forecast = {
                "available": False,
                "reason": "Forecast deferred for fast all-city artifact; dashboard selected-city model runs on demand.",
                "daily": [],
            }

        output = {
            "current": current,
            "forecast": forecast,
            "classification": forecast if forecast.get("available") else current.get("classification", {}),
            "sources": APPROVED_SOURCES["weather"],
        }
        return AgentResult(
            "WeatherDashboardAgent",
            AGENT_CONTRACTS["WeatherDashboardAgent"]["goal"],
            ["weather_daily_summary", "weather_history"],
            "ok" if current.get("variables") else "partial",
            output,
            warnings,
        )

    def _realtime_weather_packet(self, city: str) -> dict[str, Any] | None:
        meta = CITIES.get(city, {})
        lat, lon = meta.get("lat"), meta.get("lon")
        if lat is None or lon is None:
            return None
        try:
            response = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,pressure_msl",
                    "timezone": "auto",
                },
                timeout=12,
            )
            response.raise_for_status()
            current = response.json().get("current", {})
            values = {
                "temperature_2m": _safe_float(current.get("temperature_2m")),
                "relative_humidity_2m": _safe_float(current.get("relative_humidity_2m")),
                "precipitation": _safe_float(current.get("precipitation")),
                "wind_speed_10m": _safe_float(current.get("wind_speed_10m")),
                "pressure_msl": _safe_float(current.get("pressure_msl")),
            }
            values = {k: round(v, 3) for k, v in values.items() if v is not None}
            if not values:
                return None
            return {
                "city": city,
                "state": meta.get("state"),
                "date": current.get("time"),
                "source": "Open-Meteo Forecast API",
                "is_realtime": True,
                "variables": values,
                "classification": classify_weather(values),
            }
        except Exception as exc:
            logger.warning("Realtime weather fetch failed for %s: %s", city, exc)
            return None

    def _latest_weather_packet(self, city: str) -> dict[str, Any] | None:
        variables = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
        with _connect() as conn:
            if not _table_exists(conn, "weather_daily_summary"):
                return None
            latest_date = _latest_city_date(conn, "weather_daily_summary", city)
            if not latest_date:
                return None
            rows = conn.execute(
                """
                SELECT variable_id, daily_mean, unit, source, state
                FROM weather_daily_summary
                WHERE city=? AND date=? AND variable_id IN ({})
                """.format(",".join("?" for _ in variables)),
                (city, latest_date, *variables),
            ).fetchall()
        values = {
            variable_id: round(value, 3)
            for variable_id, value, *_ in rows
            if _safe_float(value) is not None
        }
        classification = classify_weather(values)
        return {
            "city": city,
            "state": rows[0][4] if rows else CITIES.get(city, {}).get("state"),
            "date": latest_date,
            "source": rows[0][3] if rows else "weather_daily_summary",
            "is_realtime": False,
            "variables": values,
            "classification": classification,
        }


class GHGDashboardAgent:
    def run(self, city: str, horizon_days: int, include_forecast: bool = True) -> AgentResult:
        warnings: list[str] = []
        current = self._latest_ghg_packet(city)
        if not current:
            warnings.append("No city_ghg_inventory rows found for city.")
            current = {"available": False, "gas_totals": [], "sector_totals": []}

        if include_forecast:
            try:
                forecast = get_monthly_ghg_forecaster().forecast_city(city, horizon_days)
            except Exception as exc:
                logger.warning("GHG forecast failed for %s: %s", city, exc)
                forecast = {"available": False, "error": str(exc), "monthly": []}
                warnings.append(f"GHG forecast unavailable: {exc}")
        else:
            forecast = {
                "available": False,
                "reason": "Forecast deferred for fast all-city artifact; dashboard selected-city model runs on demand.",
                "monthly": [],
            }

        output = {
            "current": current,
            "forecast": forecast,
            "classification": {
                "pressure_score": current.get("pressure_score"),
                "pressure_category": current.get("pressure_category"),
                "top_gas": current.get("gas_totals", [{}])[0] if current.get("gas_totals") else {},
                "top_sector": current.get("sector_totals", [{}])[0] if current.get("sector_totals") else {},
            },
            "sources": APPROVED_SOURCES["ghg"],
        }
        return AgentResult(
            "GHGDashboardAgent",
            AGENT_CONTRACTS["GHGDashboardAgent"]["goal"],
            ["city_ghg_inventory", "city_ghg_timeseries"],
            "ok" if current.get("available") else "partial",
            output,
            warnings,
        )

    def _latest_ghg_packet(self, city: str) -> dict[str, Any] | None:
        with _connect() as conn:
            if not _table_exists(conn, "city_ghg_inventory"):
                return None
            latest_year = conn.execute(
                "SELECT MAX(inventory_year) FROM city_ghg_inventory WHERE city=?",
                (city,),
            ).fetchone()
            if not latest_year or latest_year[0] is None:
                return None
            year = int(latest_year[0])
            df = pd.read_sql_query(
                """
                SELECT city, state, country, inventory_year, sector, gas,
                       SUM(co2e_total_ton) AS co2e_total_ton,
                       SUM(co2_ton) AS co2_ton,
                       SUM(ch4_ton) AS ch4_ton,
                       SUM(n2o_ton) AS n2o_ton,
                       source, citation, source_url
                FROM city_ghg_inventory
                WHERE city=? AND inventory_year=?
                GROUP BY city, state, country, inventory_year, sector, gas, source, citation, source_url
                """,
                conn,
                params=(city, year),
            )
        if df.empty:
            return None

        gas_totals = []
        for gas, col in [("co2", "co2_ton"), ("ch4", "ch4_ton"), ("n2o", "n2o_ton")]:
            native = float(df[col].fillna(0).sum())
            if native <= 0:
                continue
            gas_totals.append(
                {
                    "gas": gas,
                    "native_ton": round(native, 3),
                    "co2e_ton": round(native * GHG_GWP100[gas], 3),
                    "gwp100": GHG_GWP100[gas],
                }
            )
        gas_totals = sorted(gas_totals, key=lambda r: r["co2e_ton"], reverse=True)

        sector = (
            df.groupby("sector", dropna=False)["co2e_total_ton"]
            .sum()
            .reset_index()
            .sort_values("co2e_total_ton", ascending=False)
        )
        sector_totals = [
            {"sector": str(row["sector"]), "co2e_total_ton": round(float(row["co2e_total_ton"] or 0), 3)}
            for _, row in sector.iterrows()
            if float(row["co2e_total_ton"] or 0) > 0
        ]
        total_co2e = float(df["co2e_total_ton"].fillna(0).sum())
        pressure_score = min(100.0, total_co2e / 1_000_000.0)
        if pressure_score >= 70:
            pressure_category = "Critical"
        elif pressure_score >= 30:
            pressure_category = "High"
        elif pressure_score >= 10:
            pressure_category = "Elevated"
        else:
            pressure_category = "Managed"

        return {
            "available": True,
            "city": city,
            "state": str(df.iloc[0]["state"]),
            "country": str(df.iloc[0]["country"]),
            "inventory_year": year,
            "total_co2e_ton": round(total_co2e, 3),
            "gas_totals": gas_totals,
            "sector_totals": sector_totals,
            "pressure_score": round(pressure_score, 2),
            "pressure_category": pressure_category,
            "source": str(df.iloc[0]["source"]),
            "citation": str(df.iloc[0]["citation"]),
            "source_url": str(df.iloc[0]["source_url"]),
        }


class RiskClassificationAgent:
    def run(self, aqi: AgentResult, weather: AgentResult, ghg: AgentResult) -> AgentResult:
        aqi_class = aqi.output.get("classification", {})
        weather_class = weather.output.get("classification", {})
        ghg_class = ghg.output.get("classification", {})

        priority = _overall_priority(
            aqi_class.get("forecast_category") or aqi_class.get("current_category"),
            weather_class.get("weather_risk") or weather_class.get("overall_risk"),
            ghg_class.get("pressure_category"),
        )
        drivers = [
            aqi_class.get("dominant_pollutant") or "AQI pollutant",
            weather_class.get("temperature_category") or weather_class.get("overall_risk") or "weather stress",
            ghg_class.get("top_sector", {}).get("sector") or ghg_class.get("top_gas", {}).get("gas") or "GHG emissions",
        ]
        output = {
            "overall_priority": priority,
            "dominant_drivers": [str(d) for d in drivers if d],
            "risk_labels": {
                "aqi": aqi_class.get("forecast_category") or aqi_class.get("current_category"),
                "weather": weather_class.get("weather_risk") or weather_class.get("overall_risk"),
                "ghg": ghg_class.get("pressure_category"),
            },
        }
        return AgentResult(
            "RiskClassificationAgent",
            AGENT_CONTRACTS["RiskClassificationAgent"]["goal"],
            [],
            "ok",
            output,
            [],
        )


class MitigationPlanningAgent:
    def run(self, city: str, risk: AgentResult, aqi: AgentResult, weather: AgentResult, ghg: AgentResult) -> AgentResult:
        pollutant = str(aqi.output.get("classification", {}).get("dominant_pollutant") or "").lower()
        weather_label = str(weather.output.get("classification", {}).get("weather_risk") or weather.output.get("classification", {}).get("overall_risk") or "")
        top_sector = str(ghg.output.get("classification", {}).get("top_sector", {}).get("sector") or "").lower()
        actions: list[dict[str, str]] = []

        if pollutant in {"pm25", "pm10"}:
            actions.append({"sector": "Transport/construction", "action": "Target road dust, construction dust suppression, public transport priority, and diesel-use reduction.", "source": "CPCB/NCAP"})
        if pollutant in {"no2", "co", "o3"}:
            actions.append({"sector": "Transport/industry", "action": "Reduce NOx/VOC precursors through traffic-demand management, clean fuels, and industrial combustion controls.", "source": "CPCB AQI + IPCC AR6"})
        if "High" in weather_label or "Elevated" in weather_label:
            actions.append({"sector": "Urban resilience", "action": "Activate heat/rain/wind preparedness triggers, cool roofs, shade corridors, drainage maintenance, and emergency communication.", "source": "IMD guidance"})
        if any(key in top_sector for key in ["transport", "power", "manufacturing", "building"]):
            actions.append({"sector": "Energy and urban systems", "action": "Cut fossil-fuel demand through electrified public transport, energy efficiency, renewable procurement, and cleaner industry.", "source": "Climate TRACE/IPCC"})
        if "waste" in top_sector:
            actions.append({"sector": "Waste", "action": "Capture landfill methane, improve segregation, biomethanation, composting, and leachate controls.", "source": "Climate TRACE/IPCC"})
        if not actions:
            actions.append({"sector": "City operations", "action": "Maintain realtime monitoring, prioritize the top measured AQI/weather/GHG driver, and update mitigations after the next data refresh.", "source": "Dashboard agent rules"})

        output = {
            "city": city,
            "priority": risk.output.get("overall_priority"),
            "actions": actions,
            "sources": APPROVED_SOURCES["risk_mitigation"],
        }
        return AgentResult(
            "MitigationPlanningAgent",
            AGENT_CONTRACTS["MitigationPlanningAgent"]["goal"],
            [],
            "ok",
            output,
            [],
        )


class EvidenceRAGAgent:
    def run(self, city: str) -> AgentResult:
        output = {
            "city": city,
            "approved_sources": APPROVED_SOURCES,
            "visible_scope": "AQI + Weather + GHG only. WQI remains stored but is not included in dashboard packets.",
            "llm_rule": "Gemini may reason only from this structured packet and these source notes; it must not invent realtime values.",
        }
        return AgentResult(
            "EvidenceRAGAgent",
            AGENT_CONTRACTS["EvidenceRAGAgent"]["goal"],
            ["knowledge_base/chroma_db", "official source registry"],
            "ok",
            output,
            [],
        )


class DashboardOrchestratorAgent:
    def __init__(self) -> None:
        self.aqi_agent = AQIDashboardAgent()
        self.weather_agent = WeatherDashboardAgent()
        self.ghg_agent = GHGDashboardAgent()
        self.risk_agent = RiskClassificationAgent()
        self.mitigation_agent = MitigationPlanningAgent()
        self.evidence_agent = EvidenceRAGAgent()

    def build_city_packet(
        self,
        city: str,
        horizon_days: int = 30,
        horizon_label: str | None = None,
        include_forecasts: bool = True,
        include_realtime: bool = False,
    ) -> dict[str, Any]:
        meta = CITIES.get(city, {})
        aqi = self.aqi_agent.run(
            city,
            horizon_days,
            include_forecast=include_forecasts,
            include_realtime=include_realtime,
        )
        weather = self.weather_agent.run(
            city,
            horizon_days,
            include_forecast=include_forecasts,
            include_realtime=include_realtime,
        )
        ghg = self.ghg_agent.run(city, horizon_days, include_forecast=include_forecasts)
        risk = self.risk_agent.run(aqi, weather, ghg)
        mitigation = self.mitigation_agent.run(city, risk, aqi, weather, ghg)
        evidence = self.evidence_agent.run(city)

        packet = {
            "schema_version": "dashboard-agent-packet/v1",
            "generated_at": _now_iso(),
            "city": city,
            "state": meta.get("state"),
            "horizon_days": horizon_days,
            "horizon_label": horizon_label or f"{horizon_days} days",
            "forecast_mode": "included" if include_forecasts else "deferred_to_dashboard_on_demand",
            "realtime_mode": "included" if include_realtime else "stored_latest",
            "aqi": aqi.output,
            "weather": weather.output,
            "ghg": ghg.output,
            "risk": risk.output,
            "mitigations": mitigation.output,
            "evidence": evidence.output,
            "wqi_display_enabled": False,
            "agent_trace": [asdict(x) for x in [aqi, weather, ghg, risk, mitigation, evidence]],
        }
        return packet

    def build_all_city_packets(
        self,
        horizon_days: int = 30,
        horizon_label: str | None = None,
        include_forecasts: bool = False,
        include_realtime: bool = False,
    ) -> dict[str, Any]:
        packets = [
            self.build_city_packet(
                city,
                horizon_days=horizon_days,
                horizon_label=horizon_label,
                include_forecasts=include_forecasts,
                include_realtime=include_realtime,
            )
            for city in CITIES
        ]
        return {
            "schema_version": "dashboard-ready/v1",
            "generated_at": _now_iso(),
            "horizon_days": horizon_days,
            "horizon_label": horizon_label or f"{horizon_days} days",
            "forecast_mode": "included" if include_forecasts else "deferred_to_dashboard_on_demand",
            "realtime_mode": "included" if include_realtime else "stored_latest",
            "wqi_display_enabled": False,
            "active_agent_count": len(AGENT_CONTRACTS),
            "architecture": [
                "AQIDashboardAgent",
                "WeatherDashboardAgent",
                "GHGDashboardAgent",
                "RiskClassificationAgent",
                "MitigationPlanningAgent",
                "EvidenceRAGAgent",
                "DashboardOrchestratorAgent",
                "Gemini/Gemma reasoning layer",
                "DashboardPresenter",
            ],
            "agent_contracts": AGENT_CONTRACTS,
            "cities": packets,
        }

    def write_dashboard_ready(
        self,
        horizon_days: int = 30,
        horizon_label: str | None = None,
        path: str = DASHBOARD_READY_PATH,
        include_forecasts: bool = False,
        include_realtime: bool = False,
    ) -> dict[str, Any]:
        artifact = self.build_all_city_packets(
            horizon_days=horizon_days,
            horizon_label=horizon_label,
            include_forecasts=include_forecasts,
            include_realtime=include_realtime,
        )
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(artifact, f, indent=2)
        logger.info("Dashboard-ready agent artifact written to %s", path)
        return artifact


def build_dashboard_ready(
    horizon_days: int = 30,
    horizon_label: str | None = None,
    include_forecasts: bool = False,
    include_realtime: bool = False,
) -> dict[str, Any]:
    return DashboardOrchestratorAgent().write_dashboard_ready(
        horizon_days=horizon_days,
        horizon_label=horizon_label,
        include_forecasts=include_forecasts,
        include_realtime=include_realtime,
    )


if __name__ == "__main__":
    build_dashboard_ready()
