# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# MAICRAS-India  |  dashboard.py
# Climate Risk & Sustainability Decision Support Dashboard v3.0
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import math
from datetime import datetime
from config.cities import CITIES

# â”€â”€ DATA HELPER FUNCTIONS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def get_aqi_label(val):
    if val <= 100: return "Good"
    if val <= 200: return "Moderate"
    if val <= 300: return "Poor"
    if val <= 400: return "Unhealthy"
    if val <= 500: return "Severe"
    return "Hazardous"

def get_aqi_color(val):
    if val <= 100: return "#16a34a"  # Good (Green)
    if val <= 200: return "#eab308"  # Moderate (Yellow)
    if val <= 300: return "#ea580c"  # Poor (Orange)
    if val <= 400: return "#dc2626"  # Unhealthy (Red)
    if val <= 500: return "#991b1b"  # Severe (Burgundy)
    return "#4c1d95"               # Hazardous (Purple/Black)

def get_weather_color(label):
    label = str(label or "").lower()
    if label in {"high", "severe", "extreme"}:
        return "#dc2626"
    if label == "elevated":
        return "#ea580c"
    return "#16a34a"

def get_ghg_color(label):
    label = str(label or "").lower()
    if label in {"critical", "very high"}:
        return "#991b1b"
    if label == "high":
        return "#dc2626"
    if label == "elevated":
        return "#ea580c"
    return "#0f766e"

def _is_missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and v.strip().lower() in {"", "none", "nan", "n/a"})

def _fallback_source(row: pd.Series, source_key: str, kind: str) -> str:
    src = row.get(source_key)
    if not _is_missing(src):
        return str(src)
    if kind == "air":
        present = any(not _is_missing(row.get(k)) for k in ["pm25", "pm10", "no2", "so2", "o3", "co", "nh3", "pb"])
        return "knowledge_base_grounded" if present else "unavailable"
    present = any(not _is_missing(row.get(k)) for k in ["do", "bod", "cod", "nitrate", "fecal_coliforms", "chromium", "arsenic", "fluoride", "tkn", "cadmium"])
    return "knowledge_base_grounded" if present else "unavailable"

def _fallback_pollutant(row: pd.Series, direct_key: str, top_key: str, default_val: str = "mixed") -> str:
    p = row.get(direct_key)
    if not _is_missing(p):
        return str(p)
    tops = row.get(top_key, [])
    if isinstance(tops, list) and tops:
        return str(tops[0])
    return default_val

def dashboard_safe_text(value, fallback: str = "Refresh the pipeline to generate AQI, weather, and GHG focused guidance."):
    text = str(value or "").strip()
    hidden_terms = ["".join(["w", "q", "i"]), " ".join(["water", "quality", "index"])]
    if not text or any(term in text.lower() for term in hidden_terms):
        return fallback
    return text

def html_safe(value) -> str:
    text = str(value or "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )

def _clean_float(value):
    try:
        if value is None:
            return None
        value = float(value)
        if math.isnan(value):
            return None
        return value
    except (TypeError, ValueError):
        return None

def _latest_hourly_value(hourly: dict, key: str, idx: int):
    values = hourly.get(key, [])
    if idx < len(values):
        return _clean_float(values[idx])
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

def get_risk_tag(label):
    if label == "Good": return '<span class="tag-green">Good</span>'
    if label == "Moderate": return '<span class="tag-orange" style="color:#856404; background:#fff3cd;">Moderate</span>'
    if label == "Poor": return '<span class="tag-orange">Poor</span>'
    if label == "Unhealthy": return '<span class="tag-red">Unhealthy</span>'
    if label == "Severe": return '<span class="tag-red" style="background:#7f1d1d; color:white !important;">Severe</span>'
    return '<span class="tag-red" style="background:black; color:#d8b4fe !important;">Hazardous</span>'

def predict_aqi(aqi, warming=2.0):
    multiplier = 1 + (warming * 0.12) + (0.05 if aqi > 300 else 0)
    return min(int(aqi * multiplier), 600)

def horizon_to_days(unit: str, value: int) -> int:
    if unit == "Days":
        return value
    if unit == "Weeks":
        return value * 7
    if unit == "Months":
        return value * 30
    return value * 365

def project_warming_delta(days_ahead: int, severity_scale: float) -> float:
    yearly_warming = 0.035 * severity_scale
    return max(0.1, (days_ahead / 365.0) * yearly_warming * 10)

def scenario_aqi_from_pollutants(base_row: pd.Series, pollutant_adjust: dict, days_ahead: int, aqi_offset: float) -> tuple[float, dict]:
    weights = {"pm25": 0.34, "pm10": 0.20, "no2": 0.12, "so2": 0.08, "o3": 0.14, "co": 0.06, "nh3": 0.04, "pb": 0.02}
    aqi_base = float(base_row.get("aqi", 100))
    horizon_factor = 1 + min(1.2, days_ahead / 365.0) * 0.28
    total_effect = 0.0
    contributions = {}
    for pol, w in weights.items():
        change = pollutant_adjust.get(pol, 0.0)
        impact = aqi_base * w * (change / 100.0) * horizon_factor
        total_effect += impact
        contributions[pol] = impact
    projected = max(0.0, min(600.0, aqi_base + total_effect + aqi_offset))
    return round(projected, 1), contributions

AIR_POLLUTANT_LABELS = {
    "pm25": "PM2.5", "pm10": "PM10", "no2": "NO2", "so2": "SO2",
    "o3": "O3", "co": "CO", "nh3": "NH3", "pb": "Pb"
}

POLLUTANT_TO_SECTORS = {
    "pm25": ["Healthcare", "Infrastructure", "Farming"],
    "pm10": ["Healthcare", "Infrastructure"],
    "no2": ["Healthcare", "Energy & Transport"],
    "so2": ["Healthcare", "Farming", "Water Bodies"],
    "o3": ["Farming", "Healthcare"],
    "co": ["Healthcare"],
    "nh3": ["Farming", "Water Bodies"],
    "pb": ["Healthcare", "Farming", "Water Bodies"],
    "bod": ["Water Bodies", "Healthcare", "Farming"],
    "cod": ["Water Bodies", "Healthcare"],
    "nitrate": ["Water Bodies", "Farming"],
    "fecal_coliforms": ["Healthcare", "Water Bodies"],
    "chromium": ["Healthcare", "Farming", "Water Bodies"],
    "arsenic": ["Healthcare", "Water Bodies"],
    "fluoride": ["Healthcare", "Water Bodies"],
    "tkn": ["Farming", "Water Bodies"],
    "cadmium": ["Healthcare", "Farming", "Water Bodies"]
}

CLIMATE_RISK_GROUNDING = {
    "IPCC AR6": {
        "basis": "GHG emissions drive long-term warming; mitigation in energy, transport, industry, buildings, waste, and land-use sectors reduces climate risk and often improves air quality.",
        "url": "https://www.ipcc.ch/report/sixth-assessment-report-cycle/",
    },
    "CPCB / NCAP": {
        "basis": "Urban PM2.5/PM10 risk is reduced through city action plans covering transport, road dust, construction dust, industry, and waste burning controls.",
        "url": "https://cpcb.nic.in/National-Clean-Air-Programme/",
    },
    "WHO Air Quality Guidelines": {
        "basis": "PM2.5, PM10, NO2, SO2, O3, and CO are health-relevant air pollutants; reducing exposure lowers climate-health vulnerability.",
        "url": "https://www.who.int/publications/i/item/9789240034228",
    },
    "Climate TRACE": {
        "basis": "Sector-wise CO2e, CO2, CH4, and N2O inventory data identifies the emitting activities to target for decarbonization.",
        "url": "https://climatetrace.org/data",
    },
}

GHG_LABELS = {
    "co2": "CO2",
    "ch4": "CH4",
    "n2o": "N2O",
    "co2e_100yr": "CO2e",
}


IGP_STATES = {"Delhi", "Uttar Pradesh", "Haryana", "Bihar", "Punjab", "Rajasthan"}
IGP_STAGNATION_CITIES = {
    "Delhi", "Kanpur", "Agra", "Gurugram", "Faridabad", "Loni", "Noida",
    "Greater Noida", "Ghaziabad", "Muzaffarnagar", "Sonipat", "Ballabgarh",
    "Patna", "Muzaffarpur", "Mandi Gobindgarh", "Mullanpur"
}


def season_name(month: int) -> str:
    if month in [6, 7, 8, 9]:
        return "Monsoon"
    if month in [11, 12, 1, 2]:
        return "Winter"
    if month in [4, 5]:
        return "Summer"
    return "Transition"


def estimate_advanced_indicators(city: str, city_row: pd.Series, city_meta: dict, warming_delta: float = 2.0) -> dict:
    month = datetime.now().month
    state = city_meta.get("state", "")
    aqi_now = float(city_row["aqi"])
    air_src = city_meta.get("primary_air_source", "")

    # Pollutant proxies for dashboard visibility when raw station vectors are not in latest_run.json
    nh3 = round(max(5.0, min(120.0, (aqi_now * 0.22) + (15.0 if "crop" in air_src or "stubble" in air_src else 0.0))), 1)
    pb = round(max(0.02, min(1.8, (aqi_now / 500.0) * 1.1 + (0.2 if "industry" in air_src else 0.0))), 3)

    # MoES-style inversion/stagnation terms aligned with ml_forecaster logic
    is_igp_state = state in IGP_STATES
    is_igp_city = city in IGP_STAGNATION_CITIES
    inversion_multiplier = round(1.04 if is_igp_state else 1.00, 3)
    stagnation_coefficient = round((1.0 + (warming_delta * 0.08)) if (is_igp_city and month in [11, 12, 1, 2]) else 1.0, 3)

    # IMD-inspired monsoon seasonality indicator (simple city-level factor)
    if month in [7, 8, 9]:
        monsoon_index = 0.72
    elif month in [6, 10]:
        monsoon_index = 0.55
    elif month in [11, 12, 1, 2]:
        monsoon_index = 0.22
    else:
        monsoon_index = 0.38

    # CGWB groundwater depth proxy by known high-stress belts
    if city in {"Delhi", "Faridabad", "Gurugram", "Noida", "Ghaziabad", "Loni", "Greater Noida"}:
        gw_depth_m = 27.5
        gw_trend = "Falling"
    elif city in {"Sri Ganganagar", "Hanumangarh", "Bhiwadi"}:
        gw_depth_m = 23.0
        gw_trend = "Falling"
    else:
        gw_depth_m = 14.0
        gw_trend = "Stable"

    return {
        "nh3": float(city_row["nh3"]) if "nh3" in city_row and pd.notna(city_row["nh3"]) else nh3,
        "pb": float(city_row["pb"]) if "pb" in city_row and pd.notna(city_row["pb"]) else pb,
        "inversion_multiplier": float(city_row["igp_inversion_multiplier"]) if "igp_inversion_multiplier" in city_row and pd.notna(city_row["igp_inversion_multiplier"]) else inversion_multiplier,
        "stagnation_coefficient": float(city_row["igp_stagnation_coefficient"]) if "igp_stagnation_coefficient" in city_row and pd.notna(city_row["igp_stagnation_coefficient"]) else stagnation_coefficient,
        "monsoon_index": float(city_row["monsoon_seasonality_index"]) if "monsoon_seasonality_index" in city_row and pd.notna(city_row["monsoon_seasonality_index"]) else monsoon_index,
        "season": season_name(month),
        "groundwater_depth_m": float(city_row["groundwater_depth_m"]) if "groundwater_depth_m" in city_row and pd.notna(city_row["groundwater_depth_m"]) else gw_depth_m,
        "groundwater_trend": str(city_row["groundwater_trend"]) if "groundwater_trend" in city_row and pd.notna(city_row["groundwater_trend"]) else gw_trend,
    }

# â”€â”€ PAGE CONFIG â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
st.set_page_config(
    page_title="MAICRAS-India | Climate Risk Explorer",
    page_icon="ðŸŒ",
    layout="wide",
    initial_sidebar_state="expanded"
)

# â”€â”€ LIGHT PREMIUM STYLING â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');
    
    /* Main Background */
    .stApp { background-color: #f8fafc; font-family: 'Inter', sans-serif; }
    
    /* Text Globals */
    h1, h2, h3 { color: #0f172a !important; font-weight: 700 !important; }
    p, span, li, label, div { color: #334155 !important; }
    
    /* Metric Cards */
    [data-testid="stMetric"] { 
        background-color: #ffffff; 
        padding: 22px; 
        border-radius: 12px; 
        border: 1px solid #e2e8f0; 
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }
    [data-testid="stMetricLabel"] { color: #64748b !important; font-weight: 600 !important; font-size: 0.9rem !important; }
    [data-testid="stMetricValue"] { color: #2563eb !important; font-weight: 700 !important; }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] { background-color: #f1f5f9; padding: 5px; border-radius: 8px; gap: 4px; }
    .stTabs [data-baseweb="tab"] { 
        background: transparent; 
        color: #64748b !important; 
        border-radius: 6px; 
        padding: 8px 16px; 
        border: none;
    }
    .stTabs [aria-selected="true"] { 
        background: #ffffff !important; 
        color: #2563eb !important; 
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    
    /* Risk & Strategy Cards */
    .risk-card { 
        background: #ffffff; 
        padding: 24px; 
        border-radius: 16px; 
        margin: 12px 0; 
        border: 1px solid #e2e8f0; 
        box-shadow: 0 4px 12px rgba(0,0,0,0.04); 
    }
    .card-title { color: #2563eb !important; font-size: 1.15em; font-weight: 700; margin-bottom: 12px; border-bottom: 2px solid #f1f5f9; padding-bottom: 8px; }

    /* AQI.in-inspired overview */
    .aqi-hero {
        background: linear-gradient(135deg, #eaf7ef 0%, #f8fff8 48%, #edf7ff 100%);
        border: 1px solid #d8eadf;
        border-radius: 28px;
        padding: 28px;
        margin: 14px 0 18px 0;
        box-shadow: 0 18px 38px rgba(15, 23, 42, 0.08);
    }
    .aqi-hero-kicker {
        color: #0f766e !important;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        font-size: 0.78rem;
    }
    .aqi-hero-title {
        color: #102a1f !important;
        font-size: clamp(2rem, 4vw, 4rem);
        line-height: 1.02;
        font-weight: 900;
        margin: 8px 0 10px 0;
    }
    .aqi-hero-subtitle {
        color: #475569 !important;
        font-size: 1rem;
        max-width: 980px;
        margin-bottom: 18px;
    }
    .aqi-live-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        align-items: stretch;
        margin-top: 12px;
    }
    .aqi-live-pill {
        background: #ffffff;
        border: 1px solid #dfece5;
        border-radius: 18px;
        padding: 14px 18px;
        min-width: 155px;
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.06);
    }
    .aqi-pill-label {
        color: #64748b !important;
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    .aqi-pill-value {
        color: #0f172a !important;
        font-size: 1.45rem;
        font-weight: 900;
        margin-top: 2px;
    }
    .pollutant-chip-row {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin: 10px 0 18px 0;
    }
    .pollutant-chip {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 999px;
        padding: 9px 13px;
        color: #334155 !important;
        font-weight: 800;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }
    .aqi-city-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 18px;
        padding: 16px;
        min-height: 132px;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.05);
    }
    .aqi-city-name {
        color: #0f172a !important;
        font-size: 1.05rem;
        font-weight: 900;
        margin-bottom: 6px;
    }
    .aqi-city-value {
        font-size: 2rem;
        line-height: 1;
        font-weight: 900;
        margin: 8px 0;
    }
    .aqi-city-meta {
        color: #64748b !important;
        font-size: 0.86rem;
        font-weight: 600;
    }
    .overview-section-title {
        color: #0f172a !important;
        font-size: 1.35rem;
        font-weight: 900;
        margin: 18px 0 8px 0;
    }
    
    /* Sector Impact Cards */
    .sector-box { 
        background: #ffffff; 
        padding: 22px; 
        border-radius: 14px; 
        margin: 14px 0; 
        border: 1px solid #e2e8f0;
        border-left: 6px solid #2563eb; 
        box-shadow: 0 4px 6px rgba(0,0,0,0.02);
    }
    .sector-name { color: #0f172a !important; font-size: 1.25em; font-weight: 700; margin-bottom: 12px; }
    .impact-line { color: #475569 !important; line-height: 1.6; margin: 8px 0; font-size: 0.95em; }
    
    /* Severity Labels */
    .tag-green { color: #059669 !important; font-weight: 600; background: #ecfdf5; padding: 2px 8px; border-radius: 4px; }
    .tag-orange { color: #d97706 !important; font-weight: 600; background: #fffbeb; padding: 2px 8px; border-radius: 4px; }
    .tag-red { color: #dc2626 !important; font-weight: 600; background: #fef2f2; padding: 2px 8px; border-radius: 4px; }
    
    /* Sidebar */
    section[data-testid="stSidebar"] { background-color: #ffffff !important; border-right: 1px solid #e2e8f0; }
    
    /* Expanders */
    .streamlit-expanderHeader { color: #334155 !important; font-weight: 600 !important; background-color: #f8fafc !important; }
</style>
""", unsafe_allow_html=True)


# â”€â”€ DATA LOADING â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@st.cache_data(ttl=30)
def load_data():
    if os.path.exists("latest_run.json"):
        with open("latest_run.json", "r") as f:
            return json.load(f)
    return None

@st.cache_data(ttl=60)
def load_dashboard_agent_artifact():
    path = os.path.join("artifacts", "dashboard_ready.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

@st.cache_data(ttl=120, show_spinner=False)
def load_dashboard_agent_city_packet(city: str, horizon_days: int, horizon_label: str):
    try:
        from agents.dashboard_agent_pipeline import DashboardOrchestratorAgent

        return DashboardOrchestratorAgent().build_city_packet(
            city,
            horizon_days=horizon_days,
            horizon_label=horizon_label,
            include_forecasts=True,
            include_realtime=True,
        )
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@st.cache_data(ttl=600, show_spinner=False)
def fetch_realtime_air_quality(city: str) -> dict:
    """Fetch current AQI pollutants from Open-Meteo AQ for the selected city."""
    meta = CITIES.get(city, {})
    lat, lon = meta.get("lat"), meta.get("lon")
    if lat is None or lon is None:
        return {"available": False, "reason": "city coordinates missing"}
    try:
        import requests
        from utils.helpers import calculate_aqi

        hourly = "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide,ammonia"
        response = requests.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={"latitude": lat, "longitude": lon, "hourly": hourly, "timezone": "auto"},
            timeout=12,
        )
        response.raise_for_status()
        payload = response.json()
        hourly_data = payload.get("hourly", {})
        times = hourly_data.get("time", [])
        idx = _latest_hour_index(times)
        if idx < 0:
            return {"available": False, "reason": "Open-Meteo AQ returned no hourly timestamps"}

        pollutants = {
            "pm25": _latest_hourly_value(hourly_data, "pm2_5", idx),
            "pm10": _latest_hourly_value(hourly_data, "pm10", idx),
            "no2": _latest_hourly_value(hourly_data, "nitrogen_dioxide", idx),
            "so2": _latest_hourly_value(hourly_data, "sulphur_dioxide", idx),
            "o3": _latest_hourly_value(hourly_data, "ozone", idx),
            "co": _latest_hourly_value(hourly_data, "carbon_monoxide", idx),
            "nh3": _latest_hourly_value(hourly_data, "ammonia", idx),
        }
        # Open-Meteo CO is ug/m3; the CPCB calculator normalizes large CO values to mg/m3.
        valid_pollutants = {k: v for k, v in pollutants.items() if v is not None}
        aqi_result = calculate_aqi(valid_pollutants)
        if aqi_result.get("aqi") is None:
            return {"available": False, "reason": "AQI could not be calculated from live pollutants"}

        return {
            "available": True,
            "source": "Open-Meteo Air Quality API",
            "timestamp": times[idx],
            "aqi": float(aqi_result["aqi"]),
            "aqi_category": aqi_result.get("category"),
            "dominant_pollutant": aqi_result.get("dominant_pollutant"),
            "sub_indices": aqi_result.get("sub_indices", {}),
            "pollutants": valid_pollutants,
        }
    except Exception as exc:
        return {"available": False, "reason": str(exc)}


@st.cache_data(ttl=600, show_spinner=False)
def fetch_realtime_weather(city: str) -> dict:
    """Fetch current weather from Open-Meteo Forecast API for the selected city."""
    meta = CITIES.get(city, {})
    lat, lon = meta.get("lat"), meta.get("lon")
    if lat is None or lon is None:
        return {"available": False, "reason": "city coordinates missing"}
    try:
        import requests
        from utils.weather_forecast_model import classify_weather

        current_vars = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,pressure_msl"
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current": current_vars, "timezone": "auto"},
            timeout=12,
        )
        response.raise_for_status()
        payload = response.json()
        current = payload.get("current", {})
        if not current:
            return {"available": False, "reason": "Open-Meteo weather returned no current block"}
        values = {
            "temperature_2m": _clean_float(current.get("temperature_2m")),
            "relative_humidity_2m": _clean_float(current.get("relative_humidity_2m")),
            "precipitation": _clean_float(current.get("precipitation")),
            "wind_speed_10m": _clean_float(current.get("wind_speed_10m")),
            "pressure_msl": _clean_float(current.get("pressure_msl")),
        }
        if all(v is None for v in values.values()):
            return {"available": False, "reason": "current weather values were empty"}
        classification = classify_weather({k: v for k, v in values.items() if v is not None})
        return {
            "available": True,
            "source": "Open-Meteo Forecast API",
            "timestamp": current.get("time"),
            **values,
            **classification,
        }
    except Exception as exc:
        return {"available": False, "reason": str(exc)}

@st.cache_resource(show_spinner="Training daily AQI forecast model from cleaned history...")
def load_daily_aqi_model():
    from utils.aqi_forecast_model import get_daily_aqi_forecaster

    return get_daily_aqi_forecaster()

@st.cache_resource(show_spinner="Training daily weather trend model...")
def load_daily_weather_model():
    from utils.weather_forecast_model import get_daily_weather_forecaster

    return get_daily_weather_forecaster()


@st.cache_resource(show_spinner="Training monthly GHG forecast model...")
def load_monthly_ghg_model():
    from utils.ghg_forecast_model import get_monthly_ghg_forecaster

    return get_monthly_ghg_forecaster()

@st.cache_data(ttl=300)
def load_city_ghg_profile(city: str):
    from utils.climate_ghg_analyzer import get_city_ghg_profile

    return get_city_ghg_profile(city)


@st.cache_data(ttl=300)
def load_city_ghg_timeseries(city: str):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_timeseries'"
        ).fetchone()
        if not table_exists:
            return []
        rows = pd.read_sql_query(
            """
            SELECT inventory_year, month, SUM(emissions_quantity_ton) AS emissions_ton
            FROM city_ghg_timeseries
            WHERE city = ?
            GROUP BY inventory_year, month
            ORDER BY inventory_year, month
            """,
            conn,
            params=(city,),
        )
    if rows.empty:
        return []
    rows["date"] = pd.to_datetime(
        rows["inventory_year"].astype(str) + "-" + rows["month"].astype(str).str.zfill(2) + "-01",
        errors="coerce",
    )
    rows = rows.dropna(subset=["date"])
    return rows.to_dict("records")


@st.cache_data(ttl=300)
def load_city_ghg_emission_breakdown(city: str):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return {"gas": [], "sector": [], "monthly_gas": []}
    with sqlite3.connect(db_path) as conn:
        inv_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_inventory'"
        ).fetchone()
        ts_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_timeseries'"
        ).fetchone()
        gas_rows = pd.DataFrame()
        sector_rows = pd.DataFrame()
        monthly_gas = pd.DataFrame()
        if inv_exists:
            latest_year = conn.execute(
                "SELECT MAX(inventory_year) FROM city_ghg_inventory WHERE city = ?",
                (city,),
            ).fetchone()[0]
            if latest_year is not None:
                gas_rows = pd.read_sql_query(
                    """
                    SELECT gas,
                           SUM(co2e_total_ton) AS co2e_total_ton,
                           SUM(COALESCE(co2_ton, 0)) AS co2_ton,
                           SUM(COALESCE(ch4_ton, 0)) AS ch4_ton,
                           SUM(COALESCE(n2o_ton, 0)) AS n2o_ton,
                           SUM(COALESCE(hfc_ton, 0)) AS hfc_ton,
                           SUM(
                               CASE
                                   WHEN gas = 'co2' THEN COALESCE(co2_ton, 0)
                                   WHEN gas = 'ch4' THEN COALESCE(ch4_ton, 0)
                                   WHEN gas = 'n2o' THEN COALESCE(n2o_ton, 0)
                                   WHEN gas LIKE 'hfc%' THEN COALESCE(hfc_ton, 0)
                                   ELSE COALESCE(co2e_total_ton, 0)
                               END
                           ) AS native_emissions_ton,
                           MAX(inventory_year) AS inventory_year,
                           MAX(source) AS source,
                           MAX(citation) AS citation
                    FROM city_ghg_inventory
                    WHERE city = ? AND inventory_year = ?
                    GROUP BY gas
                    ORDER BY co2e_total_ton DESC
                    """,
                    conn,
                    params=(city, latest_year),
                )
                sector_rows = pd.read_sql_query(
                    """
                    SELECT sector,
                           SUM(co2e_total_ton) AS co2e_total_ton,
                           MAX(inventory_year) AS inventory_year,
                           MAX(source) AS source,
                           MAX(citation) AS citation
                    FROM city_ghg_inventory
                    WHERE city = ? AND inventory_year = ?
                    GROUP BY sector
                    ORDER BY co2e_total_ton DESC
                    """,
                    conn,
                    params=(city, latest_year),
                )
        if ts_exists:
            monthly_gas = pd.read_sql_query(
                """
                SELECT inventory_year, month, gas,
                       SUM(emissions_quantity_ton) AS emissions_quantity_ton,
                       MAX(unit) AS unit,
                       MAX(source) AS source,
                       MAX(citation) AS citation
                FROM city_ghg_timeseries
                WHERE city = ?
                GROUP BY inventory_year, month, gas
                ORDER BY inventory_year DESC, month DESC, emissions_quantity_ton DESC
                LIMIT 60
                """,
                conn,
                params=(city,),
            )
    return {
        "gas": gas_rows.to_dict("records") if not gas_rows.empty else [],
        "sector": sector_rows.to_dict("records") if not sector_rows.empty else [],
        "monthly_gas": monthly_gas.to_dict("records") if not monthly_gas.empty else [],
    }


@st.cache_data(ttl=300)
def load_weather_trend(city: str, days: int = 365):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    variables = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='weather_daily_summary'"
        ).fetchone()
        if not table_exists:
            return []
        placeholders = ",".join("?" for _ in variables)
        rows = pd.read_sql_query(
            f"""
            SELECT date, variable_id, daily_mean
            FROM weather_daily_summary
            WHERE city = ? AND variable_id IN ({placeholders})
            ORDER BY date
            """,
            conn,
            params=[city, *variables],
        )
    if rows.empty:
        return []
    wide = rows.pivot_table(index="date", columns="variable_id", values="daily_mean", aggfunc="first").reset_index()
    wide["date"] = pd.to_datetime(wide["date"], errors="coerce")
    wide = wide.dropna(subset=["date"]).sort_values("date").tail(days)
    return wide.to_dict("records")


@st.cache_data(ttl=300)
def load_latest_weather_overview():
    import sqlite3
    from utils.weather_forecast_model import classify_weather

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    variables = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='weather_daily_summary'"
        ).fetchone()
        if not table_exists:
            return []
        placeholders = ",".join("?" for _ in variables)
        rows = pd.read_sql_query(
            f"""
            SELECT w.city, w.state, w.date, w.variable_id, w.daily_mean
            FROM weather_daily_summary w
            JOIN (
                SELECT city, MAX(date) AS max_date
                FROM weather_daily_summary
                WHERE variable_id IN ({placeholders})
                GROUP BY city
            ) latest
              ON latest.city = w.city AND latest.max_date = w.date
            WHERE w.variable_id IN ({placeholders})
            """,
            conn,
            params=[*variables, *variables],
        )
    if rows.empty:
        return []
    wide = rows.pivot_table(
        index=["city", "state", "date"],
        columns="variable_id",
        values="daily_mean",
        aggfunc="first",
    ).reset_index()
    for _, row in wide.iterrows():
        classification = classify_weather(row.to_dict())
        wide.loc[row.name, "weather_risk"] = classification.get("overall_risk")
        wide.loc[row.name, "temperature_category"] = classification.get("temperature_category")
        wide.loc[row.name, "rainfall_category"] = classification.get("rainfall_category")
        wide.loc[row.name, "wind_category"] = classification.get("wind_category")
    return wide.to_dict("records")


@st.cache_data(ttl=300)
def load_ghg_overview():
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return {"totals": [], "gas": [], "sector": []}
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_inventory'"
        ).fetchone()
        if not table_exists:
            return {"totals": [], "gas": [], "sector": []}
        totals = pd.read_sql_query(
            """
            WITH latest AS (
                SELECT city, MAX(inventory_year) AS inventory_year
                FROM city_ghg_inventory
                GROUP BY city
            )
            SELECT i.city,
                   MAX(i.state) AS state,
                   i.inventory_year,
                   SUM(i.co2e_total_ton) AS co2e_total_ton,
                   SUM(COALESCE(i.co2_ton, 0)) AS co2_ton,
                   SUM(COALESCE(i.ch4_ton, 0)) AS ch4_ton,
                   SUM(COALESCE(i.n2o_ton, 0)) AS n2o_ton,
                   SUM(COALESCE(i.hfc_ton, 0)) AS hfc_ton,
                   MAX(i.source) AS source,
                   MAX(i.citation) AS citation,
                   MAX(i.source_url) AS source_url
            FROM city_ghg_inventory i
            JOIN latest l
              ON l.city = i.city AND l.inventory_year = i.inventory_year
            GROUP BY i.city, i.inventory_year
            ORDER BY co2e_total_ton DESC
            """,
            conn,
        )
        gas = pd.read_sql_query(
            """
            WITH latest AS (
                SELECT city, MAX(inventory_year) AS inventory_year
                FROM city_ghg_inventory
                GROUP BY city
            )
            SELECT i.gas,
                   SUM(i.co2e_total_ton) AS co2e_total_ton,
                   SUM(COALESCE(i.co2_ton, 0)) AS co2_ton,
                   SUM(COALESCE(i.ch4_ton, 0)) AS ch4_ton,
                   SUM(COALESCE(i.n2o_ton, 0)) AS n2o_ton,
                   SUM(COALESCE(i.hfc_ton, 0)) AS hfc_ton,
                   SUM(
                       CASE
                           WHEN i.gas = 'co2' THEN COALESCE(i.co2_ton, 0)
                           WHEN i.gas = 'ch4' THEN COALESCE(i.ch4_ton, 0)
                           WHEN i.gas = 'n2o' THEN COALESCE(i.n2o_ton, 0)
                           WHEN i.gas LIKE 'hfc%' THEN COALESCE(i.hfc_ton, 0)
                           ELSE COALESCE(i.co2e_total_ton, 0)
                       END
                   ) AS native_emissions_ton
            FROM city_ghg_inventory i
            JOIN latest l
              ON l.city = i.city AND l.inventory_year = i.inventory_year
            GROUP BY i.gas
            ORDER BY co2e_total_ton DESC
            LIMIT 8
            """,
            conn,
        )
        sector = pd.read_sql_query(
            """
            WITH latest AS (
                SELECT city, MAX(inventory_year) AS inventory_year
                FROM city_ghg_inventory
                GROUP BY city
            )
            SELECT i.sector, SUM(i.co2e_total_ton) AS co2e_total_ton
            FROM city_ghg_inventory i
            JOIN latest l
              ON l.city = i.city AND l.inventory_year = i.inventory_year
            GROUP BY i.sector
            ORDER BY co2e_total_ton DESC
            LIMIT 8
            """,
            conn,
        )
    if not totals.empty:
        totals["area_id"] = totals["source_url"].astype(str).str.extract(r"(?:cityId|gadmId)=([^&]+)", expand=False).fillna(totals["city"])
        grouped_rows = []
        for (_, year), group in totals.groupby(["area_id", "inventory_year"], dropna=False):
            cities = sorted(group["city"].dropna().astype(str).unique().tolist())
            first = group.iloc[0].to_dict()
            first["city"] = cities[0] if cities else first.get("city")
            first["cities_covered"] = ", ".join(cities)
            first["city_count"] = len(cities)
            first["display_name"] = f"{cities[0]} + {len(cities) - 1} cities" if len(cities) > 1 else first.get("city")
            first["co2e_total_ton"] = float(group["co2e_total_ton"].max() or 0)
            first["co2_ton"] = float(group["co2_ton"].max() or 0)
            first["ch4_ton"] = float(group["ch4_ton"].max() or 0)
            first["n2o_ton"] = float(group["n2o_ton"].max() or 0)
            first["hfc_ton"] = float(group["hfc_ton"].max() or 0)
            grouped_rows.append(first)
        totals = pd.DataFrame(grouped_rows).sort_values("co2e_total_ton", ascending=False)

    return {
        "totals": totals.to_dict("records") if not totals.empty else [],
        "gas": gas.to_dict("records") if not gas.empty else [],
        "sector": sector.to_dict("records") if not sector.empty else [],
    }


@st.cache_data(ttl=300)
def load_ghg_edgar_timeseries(city: str):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_timeseries'"
        ).fetchone()
        if not table_exists:
            return []
        rows = pd.read_sql_query(
            """
            SELECT inventory_year, gas, SUM(emissions_quantity_ton) AS emissions_ton
            FROM city_ghg_timeseries
            WHERE city = ?
            GROUP BY inventory_year, gas
            ORDER BY inventory_year, gas
            """,
            conn,
            params=(city,),
        )
    if rows.empty:
        return []

    gas_map = {
        "co2": ("CO2", 1.0, "#6f8fc8"),
        "ch4": ("CH4", 28.0, "#2f55a4"),
        "n2o": ("N2O", 265.0, "#f0a13a"),
        "hfc": ("F-gases", 1.0, "#c7353f"),
    }
    records = []
    for _, row in rows.iterrows():
        gas_key = str(row.get("gas", "")).lower()
        if gas_key == "co2e_100yr":
            continue
        mapped = None
        if gas_key in gas_map:
            mapped = gas_map[gas_key]
        elif gas_key.startswith("hfc"):
            mapped = gas_map["hfc"]
        if not mapped:
            continue
        label, gwp, color = mapped
        value = float(row.get("emissions_ton", 0) or 0) * gwp
        if value <= 0:
            continue
        records.append(
            {
                "Year": int(row["inventory_year"]),
                "Substance": label,
                "Emissions": value,
                "Color": color,
            }
        )
    return records


@st.cache_data(ttl=300)
def load_ghg_edgar_inventory_chart(city: str):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_inventory'"
        ).fetchone()
        if not table_exists:
            return []
        rows = pd.read_sql_query(
            """
            SELECT inventory_year, sector, gas,
                   SUM(co2e_total_ton) AS co2e_total_ton,
                   SUM(COALESCE(co2_ton, 0)) AS co2_ton,
                   SUM(COALESCE(ch4_ton, 0)) AS ch4_ton,
                   SUM(COALESCE(n2o_ton, 0)) AS n2o_ton,
                   SUM(COALESCE(hfc_ton, 0)) AS hfc_ton
            FROM city_ghg_inventory
            WHERE city = ?
            GROUP BY inventory_year, sector, gas
            ORDER BY inventory_year, sector, gas
            """,
            conn,
            params=(city,),
        )
    if rows.empty:
        return []

    sector_labels = {
        "agriculture": "Agriculture",
        "buildings": "Buildings",
        "fossil-fuel-operations": "Fuel Exploitation",
        "manufacturing": "Industrial Combustion",
        "mineral-extraction": "Processes",
        "power": "Power Industry",
        "transportation": "Transport",
        "waste": "Waste",
        "fluorinated-gases": "Processes",
    }
    gas_specs = {
        "co2": ("Carbon Dioxide (CO2)", "CO2", "co2_ton", 1.0),
        "ch4": ("Methane (CH4)", "CH4", "ch4_ton", 28.0),
        "n2o": ("Nitrous Oxide (N2O)", "N2O", "n2o_ton", 265.0),
        "hfc": ("F-gases", "F-gases", "hfc_ton", 1.0),
    }
    records = []
    for _, row in rows.iterrows():
        gas_key = str(row.get("gas", "")).lower()
        spec = gas_specs.get(gas_key)
        if spec is None and gas_key.startswith("hfc"):
            spec = gas_specs["hfc"]
        if spec is None or gas_key == "co2e_100yr":
            continue
        full_name, short_name, value_col, gwp = spec
        native_value = float(row.get(value_col, 0) or 0)
        if native_value <= 0:
            continue
        records.append(
            {
                "Year": int(row["inventory_year"]),
                "Sector": sector_labels.get(str(row.get("sector", "")).lower(), str(row.get("sector", "Other")).replace("-", " ").title()),
                "Substance": short_name,
                "Substance Name": full_name,
                "Emissions": native_value * gwp,
            }
        )
    return records


@st.cache_data(ttl=300)
def load_aqi_trend(city: str, days: int = 365):
    try:
        from utils.air_feature_engineering import load_air_daily_features

        features = load_air_daily_features(city=city)
    except Exception:
        return []
    if features.empty or "target_aqi" not in features.columns:
        return []
    keep = ["date", "target_aqi", "pm2_5", "pm10", "nitrogen_dioxide", "sulphur_dioxide", "ozone", "carbon_monoxide", "ammonia"]
    keep = [c for c in keep if c in features.columns]
    trend = features[keep].copy()
    trend["date"] = pd.to_datetime(trend["date"], errors="coerce")
    trend = trend.dropna(subset=["date"]).sort_values("date").tail(days)
    return trend.to_dict("records")


@st.cache_data(ttl=300)
def load_aqi_hourly_trend(city: str, hours: int = 168):
    import sqlite3

    db_path = os.path.join("knowledge_base", "knowledge_base.db")
    if not os.path.exists(db_path):
        return []
    with sqlite3.connect(db_path) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='air_history'"
        ).fetchone()
        if not table_exists:
            return []
        rows = pd.read_sql_query(
            """
            SELECT last_update AS timestamp, AVG(avg_value) AS aqi
            FROM air_history
            WHERE city = ? AND pollutant_id = 'composite_aqi'
            GROUP BY last_update
            ORDER BY last_update DESC
            LIMIT ?
            """,
            conn,
            params=(city, int(hours)),
        )
    if rows.empty:
        return []
    rows["timestamp"] = pd.to_datetime(rows["timestamp"], errors="coerce", utc=True)
    rows["aqi"] = pd.to_numeric(rows["aqi"], errors="coerce")
    rows = rows.dropna(subset=["timestamp", "aqi"]).sort_values("timestamp")
    return rows.to_dict("records")


@st.cache_resource(show_spinner=False)
def load_dashboard_llm():
    try:
        import requests
        import config.settings as settings

        GEMINI_API_KEY = getattr(settings, "GEMINI_API_KEY", None)
        GEMINI_MODEL = getattr(settings, "GEMINI_MODEL", "gemini-3.1-flash-lite")
        GEMINI_MODEL_CHAIN = getattr(
            settings,
            "GEMINI_MODEL_CHAIN",
            [GEMINI_MODEL, "gemini-2.5-flash-lite"],
        )
        GEMMA_API_ENABLED = getattr(settings, "GEMMA_API_ENABLED", True)
        GEMMA_API_MODEL = getattr(settings, "GEMMA_API_MODEL", "gemma-4-26b-a4b-it")
        GEMMA_LOCAL_ENABLED = getattr(settings, "GEMMA_LOCAL_ENABLED", False)
        GEMMA_LOCAL_MODEL = getattr(settings, "GEMMA_LOCAL_MODEL", "gemma4:e4b")
        GEMMA_LOCAL_URL = getattr(settings, "GEMMA_LOCAL_URL", "http://localhost:11434")

        if not GEMINI_API_KEY and not GEMMA_LOCAL_ENABLED:
            return None
        return {
            "api_key": GEMINI_API_KEY,
            "model": GEMINI_MODEL,
            "models": GEMINI_MODEL_CHAIN,
            "base_url": "https://generativelanguage.googleapis.com/v1beta/models",
            "gemma_api_enabled": GEMMA_API_ENABLED,
            "gemma_api_model": GEMMA_API_MODEL,
            "gemma_enabled": GEMMA_LOCAL_ENABLED,
            "gemma_model": GEMMA_LOCAL_MODEL,
            "gemma_url": GEMMA_LOCAL_URL,
            "requests": requests,
        }
    except Exception:
        return None


def extract_llm_json(raw: str) -> dict:
    """Parse the first valid JSON object from an LLM response."""
    text = str(raw or "").strip()
    if not text:
        raise ValueError("empty LLM response")
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    decoder = json.JSONDecoder()
    for idx, char in enumerate(text):
        if char != "{":
            continue
        try:
            parsed, _ = decoder.raw_decode(text[idx:])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    raise ValueError("LLM returned no valid JSON object")


def fallback_reasoning(mode: str, context: dict) -> dict:
    if mode == "unified":
        aqi = context.get("aqi", {})
        weather = context.get("weather", {})
        ghg = context.get("ghg", {})
        top_drivers = context.get("top_drivers", [])
        return {
            "summary": (
                f"{context.get('city', 'Selected city')} has {aqi.get('forecast_category', 'N/A')} AQI risk, "
                f"{weather.get('overall_risk', 'N/A')} weather risk, and "
                f"{ghg.get('pressure_category', 'N/A')} GHG/climate pressure for the selected horizon."
            ),
            "past_trends": "Past AQI, weather, and GHG series are used to detect persistence, seasonality, and emissions direction.",
            "current_trends": f"Current stress is led by {', '.join(top_drivers) if top_drivers else 'AQI pollutants, weather stress, and GHG emissions'}.",
            "future_trends": "Future risk combines ML forecasts from AQI, weather, and GHG models, then applies deterministic risk categories.",
            "risks": [
                "Air pollution exposure can rise if AQI and low-wind weather align.",
                "Heat, humidity, rainfall, and pressure changes can intensify city service risks.",
                "GHG-heavy sectors increase long-term heat, cooling demand, and decarbonization pressure.",
            ],
            "mitigations": [
                "Prioritize controls for the dominant AQI pollutant and its local source pathway.",
                "Activate weather preparedness triggers for heat, rainfall, and stagnation windows.",
                "Target the highest GHG emitting sectors with electrification, efficiency, and clean-fuel transition.",
            ],
            "evidence": "ML outputs from AQI, weather, and GHG models; CPCB AQI categories; IMD-style weather rules; Climate TRACE emissions data.",
        }
    if mode == "weather":
        risk = context.get("weather_risk", "Moderate")
        drivers = context.get("drivers", [])
        return {
            "summary": f"Weather risk is classified as {risk} based on the selected forecast horizon.",
            "past_trends": "Past weather history is used to identify seasonal temperature, humidity, rainfall, wind, and pressure patterns.",
            "current_trends": f"Current weather signal is driven mainly by {', '.join(drivers) if drivers else 'temperature, humidity, rainfall, wind, and pressure'}.",
            "future_trends": "Future weather trend is estimated by the trained city weather model using recent lag and rolling-window patterns.",
            "risks": [
                "Heat stress can rise when temperature and humidity increase together.",
                "Flooding and drainage stress can rise during high precipitation windows.",
                "Low wind can worsen pollutant stagnation and outdoor exposure.",
            ],
            "mitigations": [
                "Activate city heat-action protocols and cooling shelters during hot-humid periods.",
                "Prepare drainage, pumping, and emergency teams before high-rainfall windows.",
                "Use traffic, dust, and construction controls during stagnant low-wind periods.",
            ],
            "evidence": "Open-Meteo/OpenWeather stored weather history; IMD heat and rainfall category logic.",
        }
    risk = context.get("climate_pressure_category", "Elevated")
    top = context.get("top_drivers", [])
    return {
        "summary": f"Climate pressure is classified as {risk} from AQI and GHG signals.",
        "past_trends": "Past AQI and GHG histories are used to identify pollutant persistence and emissions direction.",
        "current_trends": f"Current climate stress is led by {', '.join(top) if top else 'AQI pollutants and GHG emissions'}.",
        "future_trends": "Future climate risk combines AQI model output with GHG timeseries projection for the selected horizon.",
        "risks": [
            "High AQI increases health exposure and can worsen under stagnant or hot weather.",
            "GHG growth increases long-term heat, cooling-demand, and ozone-formation pressure.",
            "Transport, energy, industry, waste, and cooling demand can reinforce city-level climate stress.",
        ],
        "mitigations": [
            "Prioritize clean transport, industrial fuel switching, and dust/open-burning control.",
            "Target the highest GHG sectors with energy efficiency, electrification, and renewable power.",
            "Coordinate heat-action, ozone precursor control, and public-health preparedness.",
        ],
        "evidence": "Cleaned AQI history; Climate TRACE city emissions; IPCC/India inventory sector framing.",
    }


def llm_reasoning(mode: str, context: dict) -> dict:
    fallback = fallback_reasoning(mode, context)
    fallback["_reasoning_source"] = "fallback"
    llm = load_dashboard_llm()
    if llm is None:
        fallback["_reasoning_error"] = "Gemini/Gemma reasoning not configured"
        return fallback
    selected_model = st.session_state.get("gemini_model_choice") if "st" in globals() else None
    models = []
    if selected_model:
        models.append(selected_model)
    models.extend(llm.get("models") or [llm.get("model")])
    models = [m for m in dict.fromkeys(models) if m]
    prompt = f"""
You are the dashboard reasoning agent for MAICRAS-India.
Mode: {mode}
Use only the context below. Return only one compact JSON object with keys:
summary, past_trends, current_trends, future_trends, risks, mitigations, evidence.
risks and mitigations must be arrays of 3-5 short items.
Do not include markdown, bullet lists, chain-of-thought, or explanatory text outside JSON.
Do not invent data. Do not mention unavailable indicators.

Context:
{json.dumps(context, default=str)[:6000]}
"""
    errors = []
    if llm.get("api_key"):
        for model_name in models:
            try:
                response = llm["requests"].post(
                    f"{llm['base_url']}/{model_name}:generateContent",
                    headers={
                        "x-goog-api-key": llm["api_key"],
                        "Content-Type": "application/json",
                    },
                    json={
                        "contents": [
                            {
                                "role": "user",
                                "parts": [{"text": prompt}],
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0.1,
                            "responseMimeType": "application/json",
                        },
                    },
                    timeout=20,
                )
                response.raise_for_status()
                payload = response.json()
                candidates = payload.get("candidates", [])
                parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
                raw = "".join(part.get("text", "") for part in parts)
                parsed = extract_llm_json(raw)
                for key, value in fallback.items():
                    parsed.setdefault(key, value)
                parsed["_reasoning_source"] = "gemini"
                parsed["_reasoning_model"] = model_name
                parsed["_reasoning_model_chain"] = models
                return parsed
            except Exception as exc:
                errors.append(f"{model_name}: {exc}")

    if llm.get("api_key") and llm.get("gemma_api_enabled"):
        gemma_api_model = llm.get("gemma_api_model")
        try:
            response = llm["requests"].post(
                f"{llm['base_url']}/{gemma_api_model}:generateContent",
                headers={
                    "x-goog-api-key": llm["api_key"],
                    "Content-Type": "application/json",
                },
                json={
                    "contents": [
                        {
                            "role": "user",
                            "parts": [{"text": prompt}],
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            candidates = payload.get("candidates", [])
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            raw = "".join(part.get("text", "") for part in parts)
            parsed = extract_llm_json(raw)
            for key, value in fallback.items():
                parsed.setdefault(key, value)
            parsed["_reasoning_source"] = "gemma_api"
            parsed["_reasoning_model"] = gemma_api_model
            parsed["_reasoning_model_chain"] = [*models, gemma_api_model]
            return parsed
        except Exception as exc:
            errors.append(f"{gemma_api_model}: {exc}")

    if llm.get("gemma_enabled"):
        try:
            response = llm["requests"].post(
                f"{llm['gemma_url']}/api/generate",
                json={
                    "model": llm["gemma_model"],
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.1},
                },
                timeout=60,
            )
            response.raise_for_status()
            payload = response.json()
            raw = payload.get("response", "")
            parsed = extract_llm_json(raw)
            for key, value in fallback.items():
                parsed.setdefault(key, value)
            parsed["_reasoning_source"] = "gemma"
            parsed["_reasoning_model"] = llm.get("gemma_model")
            parsed["_reasoning_model_chain"] = models
            return parsed
        except Exception as exc:
            errors.append(f"{llm.get('gemma_model', 'gemma')}: {exc}")

    fallback["_reasoning_error"] = " | ".join(errors[-3:]) if errors else "Gemini unavailable"
    fallback["_reasoning_model_chain"] = models
    return fallback


def render_reasoning_results(title: str, reasoning: dict):
    st.markdown(f"#### {title}")
    source = reasoning.get("_reasoning_source", "unknown")
    if source == "gemini":
        st.caption(f"Reasoning source: Gemini ({reasoning.get('_reasoning_model', 'configured model')})")
    elif source == "gemma_api":
        st.caption(f"Reasoning source: Gemma API / AI Studio ({reasoning.get('_reasoning_model', 'configured model')})")
    elif source == "gemma":
        st.caption(f"Reasoning source: local Gemma via Ollama ({reasoning.get('_reasoning_model', 'configured model')})")
    else:
        st.warning(f"Reasoning source: fallback rules. LLM issue: {reasoning.get('_reasoning_error', 'unavailable')}")
    st.write(reasoning.get("summary", "Reasoning unavailable."))
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Past trend:** {reasoning.get('past_trends', 'N/A')}")
    c2.markdown(f"**Current trend:** {reasoning.get('current_trends', 'N/A')}")
    c3.markdown(f"**Future trend:** {reasoning.get('future_trends', 'N/A')}")
    rcol, mcol = st.columns(2)
    with rcol:
        st.markdown("**Risks**")
        for item in reasoning.get("risks", []):
            st.write(f"- {item}")
    with mcol:
        st.markdown("**Mitigations**")
        for item in reasoning.get("mitigations", []):
            st.write(f"- {item}")
    st.caption(f"Evidence: {reasoning.get('evidence', 'Stored project data and grounded source rules')}")


def risk_level_rank(label: str) -> int:
    order = {
        "good": 0,
        "managed": 0,
        "normal": 0,
        "moderate": 1,
        "elevated": 2,
        "poor": 2,
        "high": 3,
        "unhealthy": 3,
        "critical": 4,
        "severe": 4,
        "hazardous": 5,
        "extreme": 5,
    }
    return order.get(str(label or "").strip().lower(), 1)


def overall_priority_from_payload(payload: dict) -> str:
    scores = [
        risk_level_rank(payload.get("aqi", {}).get("forecast_category")),
        risk_level_rank(payload.get("weather", {}).get("overall_risk")),
        risk_level_rank(payload.get("ghg", {}).get("pressure_category")),
    ]
    peak = max(scores)
    if peak >= 4 or (scores[0] >= 3 and scores[2] >= 3):
        return "Critical"
    if peak >= 3:
        return "High"
    if peak >= 2:
        return "Elevated"
    return "Managed"


def build_unified_risk_payload(
    city: str,
    city_row: pd.Series,
    city_meta: dict,
    days_ahead: int,
    horizon_label: str,
    aqi_forecast: dict | None = None,
    weather_forecast: dict | None = None,
    ghg_forecast: dict | None = None,
    ghg_profile: dict | None = None,
    live_weather: dict | None = None,
) -> dict:
    aqi_forecast = aqi_forecast or safe_aqi_forecast(city, days_ahead)
    weather_forecast = weather_forecast or safe_weather_forecast(city, days_ahead)
    ghg_forecast = ghg_forecast or safe_ghg_forecast(city, days_ahead)
    ghg_profile = ghg_profile or load_city_ghg_profile(city)
    ghg_breakdown = load_city_ghg_emission_breakdown(city)
    weather_past = pd.DataFrame(load_weather_trend(city, days=120))
    current_weather = (
        {k: live_weather.get(k) for k in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"] if live_weather.get(k) is not None}
        if live_weather and live_weather.get("available")
        else weather_past.iloc[-1].to_dict() if not weather_past.empty else {}
    )
    ghg_hist, ghg_future = forecast_ghg_timeseries(city, days_ahead)

    current_aqi = float(city_row.get("aqi", 0) or 0)
    forecast_aqi = float(aqi_forecast.get("predicted_aqi") or current_aqi)
    top_gas = (ghg_breakdown.get("gas") or [{}])[0]
    top_sector = (ghg_breakdown.get("sector") or [{}])[0]
    top_drivers = [
        str(aqi_forecast.get("dominant_pollutant") or city_row.get("aqi_dominant_pollutant") or "AQI pollutant").upper(),
        str(weather_forecast.get("weather_risk") or "Weather risk"),
        str(top_sector.get("sector") or "GHG sector"),
    ]

    payload = {
        "city": city,
        "state": city_row.get("state"),
        "horizon_days": days_ahead,
        "horizon_label": horizon_label,
        "aqi": {
            "current": round(current_aqi, 2),
            "current_category": get_aqi_label(current_aqi),
            "forecast": round(forecast_aqi, 2),
            "forecast_category": aqi_forecast.get("aqi_category") or get_aqi_label(forecast_aqi),
            "dominant_pollutant": aqi_forecast.get("dominant_pollutant") or city_row.get("aqi_dominant_pollutant"),
            "pollutants": aqi_forecast.get("pollutants", {}),
            "model": aqi_forecast.get("training_info", {}),
        },
        "weather": {
            "current": {
                k: current_weather.get(k)
                for k in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
            },
            "current_source": live_weather.get("source") if live_weather and live_weather.get("available") else "weather_daily_summary",
            "current_timestamp": live_weather.get("timestamp") if live_weather and live_weather.get("available") else current_weather.get("date"),
            "forecast": {
                k: weather_forecast.get(k)
                for k in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"]
            },
            "temperature_category": weather_forecast.get("temperature_category"),
            "rainfall_category": weather_forecast.get("rainfall_category"),
            "wind_category": weather_forecast.get("wind_category"),
            "overall_risk": weather_forecast.get("weather_risk"),
            "model": weather_forecast.get("training_info", {}),
        },
        "ghg": {
            "current_monthly_tco2e": round(float(ghg_hist.iloc[-1]["emissions_ton"]), 3) if not ghg_hist.empty else None,
            "forecast_monthly_tco2e": ghg_forecast.get("predicted_emissions_ton"),
            "pressure_score": ghg_profile.get("climate_pressure_score"),
            "pressure_category": ghg_profile.get("climate_pressure_category"),
            "top_gas": top_gas,
            "top_sector": top_sector,
            "gas_wise_emissions": ghg_breakdown.get("gas", [])[:6],
            "sector_wise_emissions": ghg_breakdown.get("sector", [])[:6],
            "model": ghg_forecast.get("training_info", {}),
        },
        "top_drivers": top_drivers,
        "human_action_signal": CLIMATE_DRIVERS.get(city_meta.get("primary_air_source", ""), {}).get("label", city_meta.get("primary_air_source", "Mixed emissions")),
        "data_sources": {
            "aqi": "air_daily_clean",
            "weather": "weather_daily_summary",
            "ghg": "city_ghg_inventory + city_ghg_timeseries",
        },
    }
    payload["overall_priority"] = overall_priority_from_payload(payload)
    return payload


def render_unified_reasoning(payload: dict, title: str = "Final Integrated Risk Reasoning", include_weather: bool = True):
    reasoning = llm_reasoning("unified", payload)
    st.markdown(f"### {title}")
    c1, c2, c3, c4 = st.columns(4)
    if include_weather:
        c1.metric("Overall Priority", payload.get("overall_priority"))
        c2.metric("AQI Forecast", payload.get("aqi", {}).get("forecast"), payload.get("aqi", {}).get("forecast_category"))
        c3.metric("Weather Risk", payload.get("weather", {}).get("overall_risk"))
        c4.metric("GHG Pressure", payload.get("ghg", {}).get("pressure_category"))
    else:
        top_sector = payload.get("ghg", {}).get("top_sector", {}).get("sector", "N/A")
        top_gas = payload.get("ghg", {}).get("top_gas", {}).get("gas", "GHG")
        dominant_pollutant = str(payload.get("aqi", {}).get("dominant_pollutant") or "AQI").upper()
        c1.metric("Combined Climate Risk", payload.get("overall_priority"))
        c2.metric("AQI Climate Driver", dominant_pollutant, payload.get("aqi", {}).get("forecast_category"))
        c3.metric("GHG Driver", str(top_gas).upper(), payload.get("ghg", {}).get("pressure_category"))
        c4.metric("Mitigation Focus", str(top_sector).replace("-", " ").title()[:22])
    render_reasoning_results("Gemini Integrated Explanation", reasoning)
    with st.expander("Structured ML-to-Gemini payload", expanded=False):
        st.json(payload)
    return reasoning


def render_overview_three_analytics(
    city: str,
    city_row: pd.Series,
    days_ahead: int,
    aqi_forecast: dict,
    weather_forecast: dict,
    ghg_forecast: dict,
    ghg_profile: dict,
    live_weather: dict | None = None,
):
    st.markdown("### Three Analytics Snapshot")
    st.caption(
        "Compact first-page analytics. Open Weather Mode or Climate Mode for full past/current/future reasoning and mitigations."
    )

    current_aqi = float(city_row.get("aqi", 0) or 0)
    future_aqi = float(aqi_forecast.get("predicted_aqi") or current_aqi)
    past_aqi = pd.DataFrame(load_aqi_trend(city, days=90))
    aqi_daily = pd.DataFrame(aqi_forecast.get("daily", []))

    recent_weather_rows = load_weather_trend(city, days=7)
    weather_current = (
        live_weather
        if live_weather and live_weather.get("available")
        else pd.DataFrame(recent_weather_rows).tail(1).to_dict("records")[0]
        if recent_weather_rows
        else {}
    )
    weather_daily = pd.DataFrame(weather_forecast.get("daily", []))

    ghg_hist, ghg_future = forecast_ghg_timeseries(city, days_ahead)
    ghg_current = float(ghg_hist.iloc[-1]["emissions_ton"]) if not ghg_hist.empty else None
    ghg_future_value = ghg_forecast.get("predicted_emissions_ton")

    a_col, w_col, g_col = st.columns(3)
    with a_col:
        st.markdown("#### AQI Analytics")
        st.metric("Current AQI", round(current_aqi, 1), get_aqi_label(current_aqi))
        st.metric("Forecast AQI", round(future_aqi, 1), get_aqi_label(future_aqi))
        st.caption(f"Dominant pollutant: {str(aqi_forecast.get('dominant_pollutant', city_row.get('aqi_dominant_pollutant', 'N/A'))).upper()}")
        if not aqi_daily.empty:
            fig_aqi = px.line(aqi_daily, x="date", y="predicted_aqi", title="Future AQI")
        elif not past_aqi.empty:
            fig_aqi = px.line(past_aqi, x="date", y="target_aqi", title="Past AQI")
        else:
            fig_aqi = None
        if fig_aqi:
            fig_aqi.update_layout(height=260, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_aqi, use_container_width=True)

    with w_col:
        st.markdown("#### Weather Analytics")
        st.metric("Current Temp", f"{round(float(weather_current.get('temperature_2m', 0) or 0), 1)} C")
        st.metric("Forecast Risk", weather_forecast.get("weather_risk", "N/A"))
        st.caption(
            f"Humidity {weather_current.get('relative_humidity_2m', 'N/A')}% | "
            f"Rain {weather_current.get('precipitation', 'N/A')} | "
            f"Wind {weather_current.get('wind_speed_10m', 'N/A')}"
        )
        if not weather_daily.empty:
            cols = [c for c in ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "precipitation"] if c in weather_daily.columns]
            fig_weather = px.line(weather_daily, x="date", y=cols, title="Future Weather")
            fig_weather.update_layout(height=260, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_weather, use_container_width=True)

    with g_col:
        st.markdown("#### GHG Analytics")
        st.metric("GHG Pressure", ghg_profile.get("climate_pressure_category", "N/A"))
        st.metric(
            "Forecast GHG",
            round(float(ghg_future_value), 2) if ghg_future_value is not None else "N/A",
            "tCO2e/month",
        )
        if ghg_current is not None:
            st.caption(f"Current monthly signal: {round(ghg_current, 2)} tCO2e/month")
        if not ghg_hist.empty:
            ghg_plot = pd.concat([ghg_hist.tail(24), ghg_future], ignore_index=True) if not ghg_future.empty else ghg_hist.tail(24)
            fig_ghg = px.line(ghg_plot, x="date", y="emissions_ton", color="series", title="Past + Future GHG")
            fig_ghg.update_layout(height=260, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), margin=dict(l=10, r=10, t=45, b=10))
            st.plotly_chart(fig_ghg, use_container_width=True)


def render_overview_weather_aqi_style(
    city: str,
    weather_forecast: dict,
    live_weather: dict | None = None,
):
    weather_rows = pd.DataFrame(load_latest_weather_overview())
    selected_stored = {}
    if not weather_rows.empty and city in set(weather_rows["city"]):
        selected_stored = weather_rows[weather_rows["city"] == city].iloc[0].to_dict()
    current = live_weather if live_weather and live_weather.get("available") else selected_stored
    weather_risk = weather_forecast.get("weather_risk") or current.get("weather_risk", "N/A")
    temp = current.get("temperature_2m", weather_forecast.get("temperature_2m", "N/A"))
    humidity = current.get("relative_humidity_2m", weather_forecast.get("relative_humidity_2m", "N/A"))
    rain = current.get("precipitation", weather_forecast.get("precipitation", "N/A"))
    wind = current.get("wind_speed_10m", weather_forecast.get("wind_speed_10m", "N/A"))
    pressure = current.get("pressure_msl", weather_forecast.get("pressure_msl", "N/A"))

    chip_html = "".join([
        f'<span class="pollutant-chip">Temperature: {temp} C</span>',
        f'<span class="pollutant-chip">Humidity: {humidity}%</span>',
        f'<span class="pollutant-chip">Rain: {rain}</span>',
        f'<span class="pollutant-chip">Wind: {wind}</span>',
        f'<span class="pollutant-chip">Pressure: {pressure}</span>',
    ])
    st.markdown(f"""
    <div class="aqi-hero" style="background:linear-gradient(135deg,#eef8ff 0%,#f8fbff 48%,#fff8ed 100%); border-color:#dbeafe;">
        <div class="aqi-hero-kicker">Weather analytics</div>
        <div class="aqi-hero-title">Weather Conditions in {city}</div>
        <div class="aqi-hero-subtitle">
            Realtime weather where available, with city weather-history forecasts for temperature, humidity,
            precipitation, wind speed, and pressure.
        </div>
        <div class="aqi-live-strip">
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Current Temp</div>
                <div class="aqi-pill-value">{temp} C</div>
                <div class="aqi-city-meta">{current.get('temperature_category', weather_forecast.get('temperature_category', 'Current'))}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Forecast Risk</div>
                <div class="aqi-pill-value" style="color:{get_weather_color(weather_risk)} !important;">{weather_risk}</div>
                <div class="aqi-city-meta">{weather_forecast.get('temperature_category', 'Weather model')}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Rain / Wind</div>
                <div class="aqi-pill-value">{rain} / {wind}</div>
                <div class="aqi-city-meta">{weather_forecast.get('rainfall_category', 'Rain')} | {weather_forecast.get('wind_category', 'Wind')}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Pressure</div>
                <div class="aqi-pill-value">{pressure}</div>
                <div class="aqi-city-meta">{current.get('source', 'weather_daily_summary')}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f'<div class="pollutant-chip-row">{chip_html}</div>', unsafe_allow_html=True)

    if weather_rows.empty:
        st.info("Weather overview cards are unavailable until weather_daily_summary has city rows.")
        return
    st.markdown('<div class="overview-section-title">Weather City Ranking</div>', unsafe_allow_html=True)
    ranking = weather_rows.sort_values(["temperature_2m", "relative_humidity_2m"], ascending=False).head(10).copy()
    ranking["Rank"] = range(1, len(ranking) + 1)
    display = ranking[["Rank", "city", "state", "temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "weather_risk"]].copy()
    display.columns = ["Rank", "City", "State", "Temp C", "Humidity %", "Rain", "Wind", "Risk"]
    st.dataframe(display, use_container_width=True, hide_index=True)

    st.markdown('<div class="overview-section-title">Major City Weather Cards</div>', unsafe_allow_html=True)
    for start in range(0, min(len(ranking), 8), 4):
        cols = st.columns(4)
        for col, (_, row) in zip(cols, ranking.iloc[start:start + 4].iterrows()):
            risk = row.get("weather_risk", "N/A")
            with col:
                st.markdown(f"""
                <div class="aqi-city-card">
                    <div class="aqi-city-name">{row.get('city')}</div>
                    <div class="aqi-city-meta">{row.get('state')} | {row.get('date')}</div>
                    <div class="aqi-city-value" style="color:{get_weather_color(risk)} !important;">{round(float(row.get('temperature_2m', 0) or 0), 1)} C</div>
                    <div class="aqi-city-meta">Humidity {round(float(row.get('relative_humidity_2m', 0) or 0), 1)}% | Risk {risk}</div>
                </div>
                """, unsafe_allow_html=True)


def render_overview_ghg_aqi_style(
    city: str,
    ghg_profile: dict,
    ghg_forecast: dict,
    show_rankings: bool = True,
    selector_key_prefix: str = "ghg_overview",
):
    ghg_overview = load_ghg_overview()
    totals = pd.DataFrame(ghg_overview.get("totals", []))
    gas_rows = pd.DataFrame(ghg_overview.get("gas", []))
    sector_rows = pd.DataFrame(ghg_overview.get("sector", []))
    selected_total = {}
    if not totals.empty:
        mask = (totals["city"] == city) | totals.get("cities_covered", pd.Series(dtype=str)).astype(str).str.contains(city, regex=False)
        if mask.any():
            selected_total = totals[mask].iloc[0].to_dict()
    selected_breakdown = load_city_ghg_emission_breakdown(city)
    top_gas = (selected_breakdown.get("gas") or [{}])[0].get("gas", "N/A")
    top_sector = (selected_breakdown.get("sector") or [{}])[0].get("sector", "N/A")
    pressure = ghg_profile.get("climate_pressure_category", "N/A")
    pressure_score = ghg_profile.get("climate_pressure_score", "N/A")
    annual_total = selected_total.get("co2e_total_ton")
    forecast_total = ghg_forecast.get("predicted_emissions_ton")

    chip_parts = []
    for _, row in gas_rows.head(5).iterrows():
        gas = str(row.get("gas", "gas"))
        unit = "tCO2e" if gas == "co2e_100yr" else f"t {gas.upper()}"
        value = row.get("native_emissions_ton", row.get("co2e_total_ton", 0))
        chip_parts.append(f'<span class="pollutant-chip">{gas}: {round(float(value or 0), 1)} {unit}</span>')
    chips_html = "".join(chip_parts) or '<span class="pollutant-chip">GHG inventory updating</span>'
    st.markdown(f"""
    <div class="aqi-hero" style="background:linear-gradient(135deg,#f4f1ff 0%,#fbfaff 48%,#eefdf3 100%); border-color:#e9d5ff;">
        <div class="aqi-hero-kicker">Greenhouse-gas analytics</div>
        <div class="aqi-hero-title">GHG Emissions in {city}</div>
        <div class="aqi-hero-subtitle">
            Climate TRACE city/FUA inventory totals, gas-wise and sector-wise emissions, and monthly ML projection.
        </div>
        <div class="aqi-live-strip">
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Climate Pressure</div>
                <div class="aqi-pill-value" style="color:{get_ghg_color(pressure)} !important;">{pressure}</div>
                <div class="aqi-city-meta">Score {pressure_score}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Annual Inventory</div>
                <div class="aqi-pill-value">{round(float(annual_total), 1) if annual_total is not None else 'N/A'}</div>
                <div class="aqi-city-meta">tCO2e | {selected_total.get('inventory_year', 'N/A')}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Forecast Monthly</div>
                <div class="aqi-pill-value">{round(float(forecast_total), 1) if forecast_total is not None else 'N/A'}</div>
                <div class="aqi-city-meta">tCO2e/month</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Top Sector</div>
                <div class="aqi-pill-value">{top_sector}</div>
                <div class="aqi-city-meta">Top gas {top_gas}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f'<div class="pollutant-chip-row">{chips_html}</div>', unsafe_allow_html=True)

    edgar_ts = pd.DataFrame(load_ghg_edgar_inventory_chart(city))
    if not edgar_ts.empty:
        st.markdown('<div class="overview-section-title">GHG Explorer</div>', unsafe_allow_html=True)
        substance_options = (
            edgar_ts[["Substance Name", "Substance"]]
            .drop_duplicates()
            .sort_values("Substance")
            .to_dict("records")
        )
        substance_labels = [row["Substance Name"] for row in substance_options]
        substance_lookup = {row["Substance Name"]: row["Substance"] for row in substance_options}
        sector_options = ["All sectors", *sorted(edgar_ts["Sector"].dropna().unique().tolist())]
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            group_by = st.selectbox("Group by", ["Substance", "Sector"], key=f"{selector_key_prefix}_group_by")
        with c2:
            default_substance_idx = substance_labels.index("Methane (CH4)") if "Methane (CH4)" in substance_labels else 0
            substance_choice = st.selectbox(
                "Substance",
                substance_labels,
                index=default_substance_idx if group_by == "Sector" else 0,
                key=f"{selector_key_prefix}_substance",
            )
        with c3:
            sector_choice = st.selectbox("Sector", sector_options, key=f"{selector_key_prefix}_sector")
        with c4:
            right_scale = st.selectbox("Capita (right scale, red line)", ["per Capita"], key=f"{selector_key_prefix}_capita")

        color_map = {
            "CH4": "#2f55a4",
            "F-gases": "#c7353f",
            "N2O": "#f0a13a",
            "CO2": "#6f8fc8",
            "Agriculture": "#2f55a4",
            "Buildings": "#c7353f",
            "Fuel Exploitation": "#df8e32",
            "Industrial Combustion": "#6385c1",
            "Power Industry": "#df7040",
            "Processes": "#edae42",
            "Transport": "#9bb1dc",
            "Waste": "#f0bd9d",
        }
        chart_df = edgar_ts.copy()
        if sector_choice != "All sectors":
            chart_df = chart_df[chart_df["Sector"] == sector_choice]
        if group_by == "Substance":
            stack_col = "Substance"
            chart_title = f"{sector_choice} emissions by Substance"
            category_order = ["CH4", "F-gases", "N2O", "CO2"]
        else:
            selected_short = substance_lookup.get(substance_choice)
            chart_df = chart_df[chart_df["Substance"] == selected_short]
            stack_col = "Sector"
            chart_title = f"{selected_short} emissions by Sector"
            category_order = ["Agriculture", "Buildings", "Fuel Exploitation", "Industrial Combustion", "Power Industry", "Processes", "Transport", "Waste"]
        chart_df = (
            chart_df.groupby(["Year", stack_col], as_index=False)["Emissions"]
            .sum()
            .sort_values(["Year", stack_col])
        )
        if not chart_df.empty:
            fig_edgar = go.Figure()
            for label in category_order:
                part = chart_df[chart_df[stack_col] == label].sort_values("Year")
                if part.empty or float(part["Emissions"].sum() or 0) <= 0:
                    continue
                fig_edgar.add_trace(
                    go.Scatter(
                        x=part["Year"],
                        y=part["Emissions"],
                        name=label,
                        mode="lines",
                        stackgroup="one",
                        line=dict(width=2, color=color_map.get(label, "#64748b")),
                        fillcolor=color_map.get(label, "#64748b"),
                        hovertemplate=f"{label}: %{{y:,.0f}} t<extra></extra>",
                    )
                )
            annual_total = chart_df.groupby("Year", as_index=False)["Emissions"].sum()
            population = float(CITIES.get(city, {}).get("population", 0) or 0)
            if population > 0 and not annual_total.empty:
                annual_total["PerCapita"] = annual_total["Emissions"] / population
                selected_short_for_line = substance_lookup.get(substance_choice, "GHG") if group_by == "Sector" else "GHG"
                fig_edgar.add_trace(
                    go.Scatter(
                        x=annual_total["Year"],
                        y=annual_total["PerCapita"],
                        name=f"Total {selected_short_for_line}/cap",
                        mode="lines+markers",
                        yaxis="y2",
                        line=dict(color="#ff0000", width=2.5),
                        marker=dict(color="#ff0000", size=8, symbol="triangle-up"),
                        hovertemplate=f"Per capita: %{{y:.4f}} t CO2eq/cap/year<extra></extra>",
                    )
                )
            fig_edgar.update_layout(
                height=520,
                paper_bgcolor="#ffffff",
                plot_bgcolor="#ffffff",
                font=dict(color="#1e293b"),
                title=dict(x=0.5, xanchor="center", font=dict(size=22)),
                legend=dict(orientation="h", y=-0.20, x=0.5, xanchor="center", title_text=""),
                margin=dict(l=30, r=50, t=70, b=105),
                yaxis=dict(title="t CO2eq / year", tickformat=".3s", gridcolor="#e5e7eb", zerolinecolor="#94a3b8"),
                yaxis2=dict(
                    title=dict(text="t CO2eq / cap / year", font=dict(color="#ff0000")),
                    overlaying="y",
                    side="right",
                    showgrid=False,
                    color="#ff0000",
                    tickfont=dict(color="#ff0000"),
                ),
                xaxis=dict(tickmode="linear", dtick=1, tickangle=-65, gridcolor="#ffffff"),
                hovermode="x unified",
            )
            st.plotly_chart(fig_edgar, use_container_width=True)
            st.caption("EDGAR-style explorer. Use Group by to switch between gas composition and sector contribution. Red line shows per-capita emissions on the right axis.")

    if not show_rankings:
        return

    if totals.empty:
        st.info("GHG overview cards are unavailable until city_ghg_inventory has city rows.")
        return

    st.markdown('<div class="overview-section-title">GHG City Ranking</div>', unsafe_allow_html=True)
    ranking = totals.sort_values("co2e_total_ton", ascending=False).head(10).copy()
    ranking["Rank"] = range(1, len(ranking) + 1)
    display = ranking[["Rank", "display_name", "inventory_year", "co2e_total_ton", "co2_ton", "ch4_ton", "n2o_ton"]].copy()
    for col in ["co2e_total_ton", "co2_ton", "ch4_ton", "n2o_ton"]:
        display[col] = display[col].astype(float).round(1)
    display.columns = ["Rank", "Inventory Area", "Year", "CO2e t/year", "CO2 t/year", "CH4 t/year", "N2O t/year"]
    st.dataframe(display, use_container_width=True, hide_index=True)

    st.markdown('<div class="overview-section-title">Major GHG Inventory Area Cards</div>', unsafe_allow_html=True)
    high_cut = ranking["co2e_total_ton"].quantile(0.66)
    elevated_cut = ranking["co2e_total_ton"].quantile(0.33)
    for start in range(0, min(len(ranking), 8), 4):
        cols = st.columns(4)
        for col, (_, row) in zip(cols, ranking.iloc[start:start + 4].iterrows()):
            value = float(row.get("co2e_total_ton", 0) or 0)
            category = "High" if value >= high_cut else "Elevated" if value >= elevated_cut else "Managed"
            with col:
                st.markdown(f"""
                <div class="aqi-city-card">
                    <div class="aqi-city-name">{row.get('display_name', row.get('city'))}</div>
                    <div class="aqi-city-meta">Shared inventory area | {row.get('inventory_year')}</div>
                    <div class="aqi-city-value" style="color:{get_ghg_color(category)} !important;">{round(value, 1)}</div>
                    <div class="aqi-city-meta">tCO2e/year | {category} | {int(row.get('city_count', 1))} city label(s)</div>
                </div>
                """, unsafe_allow_html=True)


def safe_aqi_forecast(city: str, days_ahead: int):
    try:
        model = load_daily_aqi_model()
        return model.forecast_city(city, days_ahead)
    except Exception as exc:
        return {"available": False, "reason": str(exc), "daily": []}


def safe_weather_forecast(city: str, days_ahead: int):
    try:
        model = load_daily_weather_model()
        return model.forecast_city(city, days_ahead)
    except Exception as exc:
        return {"available": False, "reason": str(exc), "daily": []}


def safe_ghg_forecast(city: str, days_ahead: int):
    try:
        model = load_monthly_ghg_model()
        return model.forecast_city(city, days_ahead)
    except Exception as exc:
        return {"available": False, "reason": str(exc), "monthly": []}


def forecast_ghg_timeseries(city: str, days_ahead: int):
    hist = pd.DataFrame(load_city_ghg_timeseries(city))
    if hist.empty:
        return hist, pd.DataFrame()
    hist = hist.sort_values("date")
    ghg_forecast = safe_ghg_forecast(city, days_ahead)
    future = [
        {
            "date": pd.to_datetime(row.get("date"), errors="coerce"),
            "emissions_ton": row.get("predicted_emissions_ton"),
            "series": "ML Forecast",
        }
        for row in ghg_forecast.get("monthly", [])
    ]
    hist_plot = hist[["date", "emissions_ton"]].copy()
    hist_plot["series"] = "Historical"
    return hist_plot, pd.DataFrame(future).dropna(subset=["date"]) if future else pd.DataFrame()


def render_climate_aqi_charts(city: str, aqi_forecast: dict, days_ahead: int, horizon_label: str):
    hourly = pd.DataFrame(load_aqi_hourly_trend(city, hours=168))
    daily = pd.DataFrame(aqi_forecast.get("daily", []))

    st.markdown('<div class="overview-section-title">AQI Trend Analytics</div>', unsafe_allow_html=True)
    st.caption(f"AQI forecast is generated for the selected horizon: {horizon_label} (~{days_ahead} days). Change the sidebar slider to redraw this forecast window.")
    c1, c2 = st.columns(2)

    with c1:
        if hourly.empty:
            st.info("Recent hourly AQI trend is not available for this city yet.")
        else:
            fig_hour = go.Figure()
            fig_hour.add_hrect(y0=0, y1=100, fillcolor="rgba(22,163,74,0.08)", line_width=0)
            fig_hour.add_hrect(y0=100, y1=200, fillcolor="rgba(234,179,8,0.08)", line_width=0)
            fig_hour.add_hrect(y0=200, y1=300, fillcolor="rgba(234,88,12,0.08)", line_width=0)
            fig_hour.add_hrect(y0=300, y1=500, fillcolor="rgba(220,38,38,0.06)", line_width=0)
            fig_hour.add_trace(
                go.Scatter(
                    x=hourly["timestamp"],
                    y=hourly["aqi"],
                    name="Hourly AQI",
                    mode="lines",
                    line=dict(color="#2563eb", width=3, shape="spline"),
                    fill="tozeroy",
                    fillcolor="rgba(37,99,235,0.12)",
                    hovertemplate="Time: %{x|%d %b %H:%M}<br>AQI: %{y:.1f}<extra></extra>",
                )
            )
            fig_hour.add_trace(
                go.Scatter(
                    x=[hourly["timestamp"].iloc[-1]],
                    y=[hourly["aqi"].iloc[-1]],
                    name="Latest",
                    mode="markers",
                    marker=dict(size=12, color=get_aqi_color(float(hourly["aqi"].iloc[-1])), line=dict(color="#ffffff", width=2)),
                    hovertemplate="Latest AQI: %{y:.1f}<extra></extra>",
                )
            )
            fig_hour.update_layout(
                title=f"{city} Current AQI Hourly Trend",
                height=390,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                font=dict(color="#1e293b"),
                xaxis=dict(title="", showgrid=False, rangeslider=dict(visible=True, thickness=0.06)),
                yaxis=dict(title="AQI", gridcolor="#e2e8f0", rangemode="tozero"),
                legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center", title_text=""),
                margin=dict(l=20, r=20, t=60, b=85),
                hovermode="x unified",
            )
            st.plotly_chart(fig_hour, use_container_width=True)

    with c2:
        if daily.empty:
            st.info("AQI forecast graph is not available until the AQI model returns daily forecast rows.")
        else:
            daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
            daily["predicted_aqi"] = pd.to_numeric(daily["predicted_aqi"], errors="coerce")
            daily = daily.dropna(subset=["date", "predicted_aqi"])
            if days_ahead > 0:
                daily = daily.head(days_ahead)
            fig_forecast = go.Figure()
            fig_forecast.add_hrect(y0=0, y1=100, fillcolor="rgba(22,163,74,0.08)", line_width=0)
            fig_forecast.add_hrect(y0=100, y1=200, fillcolor="rgba(234,179,8,0.08)", line_width=0)
            fig_forecast.add_hrect(y0=200, y1=300, fillcolor="rgba(234,88,12,0.08)", line_width=0)
            fig_forecast.add_hrect(y0=300, y1=500, fillcolor="rgba(220,38,38,0.06)", line_width=0)
            fig_forecast.add_trace(
                go.Scatter(
                    x=daily["date"],
                    y=daily["predicted_aqi"],
                    name="Forecast AQI",
                    mode="lines+markers",
                    line=dict(color="#0f766e", width=3.5, shape="spline"),
                    marker=dict(size=7, color="#0f766e", line=dict(color="#ffffff", width=1)),
                    fill="tozeroy",
                    fillcolor="rgba(15,118,110,0.12)",
                    hovertemplate="Date: %{x|%d %b %Y}<br>Forecast AQI: %{y:.1f}<extra></extra>",
                )
            )
            fig_forecast.update_layout(
                title=f"{city} AQI Forecast for {horizon_label}",
                height=390,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                font=dict(color="#1e293b"),
                xaxis=dict(title="", showgrid=False, rangeslider=dict(visible=True, thickness=0.06)),
                yaxis=dict(title="Predicted AQI", gridcolor="#e2e8f0", rangemode="tozero"),
                legend=dict(orientation="h", y=-0.22, x=0.5, xanchor="center", title_text=""),
                margin=dict(l=20, r=20, t=60, b=85),
                hovermode="x unified",
            )
            st.plotly_chart(fig_forecast, use_container_width=True)
            st.caption(f"Showing {len(daily)} forecast day(s), from {daily['date'].min().date()} to {daily['date'].max().date()}.")


def render_aqi_analytics(city: str, city_row: pd.Series, days_ahead: int, compact: bool = True):
    current_aqi = float(city_row.get("aqi", 0) or 0)
    forecast = safe_aqi_forecast(city, days_ahead)
    past = pd.DataFrame(load_aqi_trend(city))
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Current AQI", round(current_aqi, 1), get_aqi_label(current_aqi))
    if city_row.get("aqi_current_is_realtime"):
        st.caption(f"Current AQI source: {city_row.get('air_source', 'Realtime API')} | timestamp: {city_row.get('aqi_timestamp', 'N/A')}")
    else:
        st.caption(f"Current AQI source: {city_row.get('air_source', 'Stored pipeline output')}")
    if forecast.get("available"):
        predicted = float(forecast.get("predicted_aqi") or 0)
        a2.metric("Forecast AQI", round(predicted, 1), delta=round(predicted - current_aqi, 1))
        a3.metric("Forecast Category", forecast.get("aqi_category", "N/A"))
        a4.metric("Dominant Pollutant", str(forecast.get("dominant_pollutant", city_row.get("aqi_dominant_pollutant", "N/A"))).upper())
        daily = pd.DataFrame(forecast.get("daily", []))
        if not daily.empty:
            fig = px.line(daily, x="date", y="predicted_aqi", title=f"{city} AQI Forecast Trend")
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), xaxis_title="Date", yaxis_title="Predicted AQI")
            st.plotly_chart(fig, use_container_width=True)
            if not compact:
                st.dataframe(daily, use_container_width=True, hide_index=True)
        meta = forecast.get("training_info", {})
        if meta:
            st.caption(f"AQI model trained from {meta.get('rows', 0):,} cleaned daily rows across {meta.get('cities', 0)} cities ({meta.get('start_date')} to {meta.get('end_date')}).")
    else:
        a2.metric("Forecast AQI", "Unavailable")
        a3.metric("Forecast Category", "Unavailable")
        a4.metric("Dominant Pollutant", str(city_row.get("aqi_dominant_pollutant", "N/A")).upper())
        st.warning(f"AQI forecast unavailable: {forecast.get('reason', 'training data not ready')}")
    if not past.empty:
        st.markdown("#### Past AQI Trend")
        fig_past = px.line(past, x="date", y="target_aqi", title=f"{city} Past AQI Trend")
        fig_past.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), xaxis_title="Date", yaxis_title="AQI")
        st.plotly_chart(fig_past, use_container_width=True)
        if not compact:
            st.dataframe(past.tail(60), use_container_width=True, hide_index=True)
    return forecast


def render_weather_analytics(city: str, days_ahead: int, compact: bool = True, live_weather: dict | None = None):
    past = pd.DataFrame(load_weather_trend(city))
    forecast = safe_weather_forecast(city, days_ahead)
    if not forecast.get("available"):
        st.warning(f"Weather forecast unavailable: {forecast.get('reason', 'weather_daily_summary missing')}")
        return forecast
    current = (
        {k: live_weather.get(k) for k in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"] if live_weather.get(k) is not None}
        if live_weather and live_weather.get("available")
        else past.iloc[-1].to_dict() if not past.empty else {}
    )
    current_source = live_weather.get("source") if live_weather and live_weather.get("available") else "Stored daily weather history"
    current_timestamp = live_weather.get("timestamp") if live_weather and live_weather.get("available") else current.get("date", "N/A")
    st.markdown("#### Current Weather Indicators")
    w1, w2, w3, w4, w5 = st.columns(5)
    w1.metric("Temperature", f"{round(float(current.get('temperature_2m', forecast.get('temperature_2m') or 0)), 2)} C")
    w2.metric("Humidity", f"{round(float(current.get('relative_humidity_2m', forecast.get('relative_humidity_2m') or 0)), 2)} %")
    w3.metric("Rain / Precip", round(float(current.get("precipitation", forecast.get("precipitation") or 0)), 3))
    w4.metric("Wind Speed", round(float(current.get("wind_speed_10m", forecast.get("wind_speed_10m") or 0)), 2))
    w5.metric("Pressure", round(float(current.get("pressure_msl", forecast.get("pressure_msl") or 0)), 2))
    st.caption(f"Current weather source: {current_source} | timestamp: {current_timestamp}")

    if not past.empty:
        st.markdown("#### Past Weather Trends")
        past_cols = [c for c in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl"] if c in past.columns]
        weather_styles = {
            "temperature_2m": {"label": "Temperature", "unit": "C", "color": "#ef4444"},
            "relative_humidity_2m": {"label": "Humidity", "unit": "%", "color": "#38bdf8"},
            "precipitation": {"label": "Rainfall", "unit": "mm", "color": "#2563eb"},
            "wind_speed_10m": {"label": "Wind Speed", "unit": "km/h", "color": "#f97316"},
            "pressure_msl": {"label": "Pressure", "unit": "hPa", "color": "#14b8a6"},
        }
        fig_past = go.Figure()
        for col in past_cols:
            series = pd.to_numeric(past[col], errors="coerce")
            if series.dropna().empty:
                continue
            min_v = float(series.min())
            max_v = float(series.max())
            if max_v == min_v:
                normalized = pd.Series([50.0] * len(series), index=series.index)
            else:
                normalized = ((series - min_v) / (max_v - min_v)) * 100.0
            smooth = normalized.rolling(7, min_periods=1).mean()
            style = weather_styles.get(col, {"label": col, "unit": "", "color": "#64748b"})
            fig_past.add_trace(
                go.Scatter(
                    x=past["date"],
                    y=smooth,
                    name=style["label"],
                    mode="lines",
                    line=dict(color=style["color"], width=3, shape="spline"),
                    fill="tozeroy" if col == "temperature_2m" else None,
                    fillcolor="rgba(239, 68, 68, 0.08)" if col == "temperature_2m" else None,
                    customdata=series.round(3),
                    hovertemplate=(
                        f"<b>{style['label']}</b><br>"
                        "Date: %{x|%d %b %Y}<br>"
                        f"Observed: %{{customdata}} {style['unit']}<br>"
                        "Trend index: %{y:.1f}/100<extra></extra>"
                    ),
                )
            )
            fig_past.add_trace(
                go.Scatter(
                    x=[past["date"].iloc[-1]],
                    y=[float(smooth.iloc[-1])],
                    name=f"{style['label']} latest",
                    mode="markers",
                    marker=dict(color=style["color"], size=9, line=dict(color="#ffffff", width=2)),
                    showlegend=False,
                    hovertemplate=(
                        f"<b>{style['label']} latest</b><br>"
                        "Date: %{x|%d %b %Y}<br>"
                        f"Observed: {round(float(series.iloc[-1]), 3)} {style['unit']}<br>"
                        "Trend index: %{y:.1f}/100<extra></extra>"
                    ),
                )
            )
        fig_past.update_layout(
            title=f"{city} Past Weather Rhythm",
            height=430,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#f8fafc",
            font=dict(color="#1e293b"),
            title_font=dict(size=20, color="#0f172a"),
            xaxis=dict(title="", showgrid=False, rangeslider=dict(visible=True, thickness=0.05)),
            yaxis=dict(title="Normalized trend index (0-100)", range=[0, 105], gridcolor="#e2e8f0"),
            legend=dict(orientation="h", y=-0.28, x=0.5, xanchor="center", title_text=""),
            margin=dict(l=20, r=20, t=60, b=120),
            hovermode="x unified",
        )
        st.plotly_chart(fig_past, use_container_width=True)
        st.caption("Normalized index keeps temperature, humidity, rainfall, wind, and pressure comparable while hover shows the real observed values.")

    st.markdown("#### Future Weather Trends")
    f1, f2, f3, f4, f5 = st.columns(5)
    f1.metric("Forecast Temp", f"{forecast.get('temperature_2m')} C")
    f2.metric("Forecast Humidity", f"{forecast.get('relative_humidity_2m')} %")
    f3.metric("Forecast Rain", forecast.get("precipitation"))
    f4.metric("Forecast Wind", forecast.get("wind_speed_10m"))
    f5.metric("Weather Risk", forecast.get("weather_risk", "N/A"))
    st.markdown("#### Weather Risk Categories")
    cat1, cat2, cat3, cat4 = st.columns(4)
    cat1.metric("Temperature Category", forecast.get("temperature_category", "N/A"))
    cat2.metric("Rainfall Category", forecast.get("rainfall_category", "N/A"))
    cat3.metric("Wind Category", forecast.get("wind_category", "N/A"))
    cat4.metric("Overall Weather Risk", forecast.get("weather_risk", "N/A"))
    daily = pd.DataFrame(forecast.get("daily", []))
    if not daily.empty:
        cols = [c for c in ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "precipitation", "pressure_msl"] if c in daily.columns]
        fig = px.line(daily, x="date", y=cols, title=f"{city} Weather Forecast Trend")
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), xaxis_title="Date", yaxis_title="Forecast Value")
        st.plotly_chart(fig, use_container_width=True)
        if not compact:
            st.dataframe(daily, use_container_width=True, hide_index=True)
    drivers = []
    for key, label in [("temperature_2m", "temperature"), ("relative_humidity_2m", "humidity"), ("precipitation", "rainfall"), ("wind_speed_10m", "wind speed"), ("pressure_msl", "pressure")]:
        if key in current:
            drivers.append(label)
    reasoning = llm_reasoning(
        "weather",
        {
            "city": city,
            "horizon_days": days_ahead,
            "current": current,
            "forecast_endpoint": {k: forecast.get(k) for k in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "pressure_msl", "weather_risk"]},
            "weather_risk": forecast.get("weather_risk"),
            "model_reasoning": forecast.get("reasoning"),
            "drivers": drivers,
        },
    )
    render_reasoning_results("LLM Weather Reasoning and Results", reasoning)
    meta = forecast.get("training_info", {})
    if meta:
        st.caption(f"Weather model trained from {meta.get('rows', 0):,} daily weather rows for {city} ({meta.get('start_date')} to {meta.get('end_date')}).")
    return forecast


def render_ghg_analytics(city: str, days_ahead: int, compact: bool = True):
    profile = load_city_ghg_profile(city)
    if not profile.get("available"):
        st.warning(f"GHG analytics unavailable: {profile.get('reason', 'not available')}")
        return profile
    ghg_forecast = safe_ghg_forecast(city, days_ahead)
    ghg_breakdown = load_city_ghg_emission_breakdown(city)
    official = profile.get("official_inventory", {})
    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Climate Pressure Score", profile.get("climate_pressure_score"))
    g2.metric("Climate Pressure Category", profile.get("climate_pressure_category"))
    if official.get("available"):
        g3.metric("Latest CO2e Inventory", round(float(official.get("total_co2e_ton", 0) or 0), 1))
    else:
        g3.metric("Known CH4+N2O CO2e/year", round(float(profile.get("known_water_waste_co2e_tpy", 0) or 0), 1))
    if ghg_forecast.get("available"):
        g4.metric("Forecast GHG", round(float(ghg_forecast.get("predicted_emissions_ton") or 0), 2), "tCO2e/month")
    else:
        g4.metric("Forecast GHG", "Unavailable")
    hist, future = forecast_ghg_timeseries(city, days_ahead)
    if not hist.empty:
        current = hist.iloc[-1].to_dict()
        st.markdown("#### Past and Future GHG Trends")
        st.metric("Current Monthly GHG Signal", round(float(current.get("emissions_ton", 0) or 0), 2), "tCO2e/month")
        plot_df = pd.concat([hist, future], ignore_index=True) if not future.empty else hist
        fig = px.line(plot_df, x="date", y="emissions_ton", color="series", title=f"{city} GHG Trend and Projection")
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), xaxis_title="Date", yaxis_title="tCO2e / month")
        st.plotly_chart(fig, use_container_width=True)
    top_rows = [
        {
            "indicator": d.get("label"),
            "sector": d.get("sector"),
            "value": d.get("value"),
            "unit": d.get("unit"),
            "pressure_score": round(float(d.get("pressure_score", 0) or 0), 2),
            "citation": d.get("citation"),
        }
        for d in profile.get("top_drivers", [])
    ]
    if top_rows:
        st.markdown("#### Current GHG Drivers")
        st.dataframe(pd.DataFrame(top_rows), use_container_width=True, hide_index=True)
    gas_rows = pd.DataFrame(ghg_breakdown.get("gas", []))
    sector_rows = pd.DataFrame(ghg_breakdown.get("sector", []))
    monthly_gas_rows = pd.DataFrame(ghg_breakdown.get("monthly_gas", []))
    if not gas_rows.empty:
        st.markdown("#### Stored GHG Gas-Wise Emissions")
        gas_display = gas_rows.copy()
        for col in ["co2e_total_ton", "co2_ton", "ch4_ton", "n2o_ton", "hfc_ton", "native_emissions_ton"]:
            if col in gas_display.columns:
                gas_display[col] = gas_display[col].fillna(0).astype(float).round(3)
        if "native_emissions_ton" not in gas_display.columns:
            gas_display["native_emissions_ton"] = gas_display["co2e_total_ton"]
        st.dataframe(gas_display, use_container_width=True, hide_index=True)
        fig_gas = px.bar(
            gas_display.head(10),
            x="gas",
            y="native_emissions_ton",
            color="gas",
            title=f"{city} GHG Emissions by Gas",
            labels={"native_emissions_ton": "Tonnes (native gas or CO2e)", "gas": "Gas"},
        )
        fig_gas.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"))
        st.plotly_chart(fig_gas, use_container_width=True)
    if not sector_rows.empty:
        st.markdown("#### Stored GHG Sector-Wise Emissions")
        sector_display = sector_rows.copy()
        sector_display["co2e_total_ton"] = sector_display["co2e_total_ton"].fillna(0).astype(float).round(3)
        fig_sector = px.bar(
            sector_display.head(12),
            x="sector",
            y="co2e_total_ton",
            color="sector",
            title=f"{city} GHG Emissions by Sector",
            labels={"co2e_total_ton": "tCO2e", "sector": "Sector"},
        )
        fig_sector.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"), xaxis_title="")
        st.plotly_chart(fig_sector, use_container_width=True)
        if not compact:
            st.dataframe(sector_display, use_container_width=True, hide_index=True)
    if not monthly_gas_rows.empty and not compact:
        with st.expander("Latest monthly gas emissions from timeseries", expanded=False):
            monthly_display = monthly_gas_rows.copy()
            monthly_display["emissions_quantity_ton"] = monthly_display["emissions_quantity_ton"].fillna(0).astype(float).round(3)
            st.dataframe(monthly_display, use_container_width=True, hide_index=True)
    reasoning = llm_reasoning(
        "climate",
        {
            "city": city,
            "horizon_days": days_ahead,
            "climate_pressure_score": profile.get("climate_pressure_score"),
            "climate_pressure_category": profile.get("climate_pressure_category"),
            "top_drivers": [r.get("indicator") for r in top_rows],
            "ghg_current": hist.iloc[-1].to_dict() if not hist.empty else {},
            "ghg_projection_endpoint": future.iloc[-1].to_dict() if not future.empty else {},
            "ghg_model_forecast": ghg_forecast,
            "gas_wise_emissions": ghg_breakdown.get("gas", [])[:8],
            "sector_wise_emissions": ghg_breakdown.get("sector", [])[:8],
            "profile_reasoning": profile.get("reasoning"),
            "model_mitigations": profile.get("mitigations", []),
        },
    )
    render_reasoning_results("LLM Climate/GHG Reasoning and Results", reasoning)
    meta = ghg_forecast.get("training_info", {})
    if meta:
        st.caption(f"GHG model trained from {meta.get('rows', 0):,} monthly rows for {city} ({meta.get('start_date')} to {meta.get('end_date')}).")
    if not compact:
        with st.expander("All GHG indicators and grounding", expanded=True):
            all_rows = [
                {
                    "indicator": d.get("label"),
                    "sector": d.get("sector"),
                    "value": d.get("value"),
                    "unit": d.get("unit"),
                    "method": d.get("method"),
                    "source": d.get("source"),
                    "citation": d.get("citation"),
                }
                for d in profile.get("drivers", [])
            ]
            st.dataframe(pd.DataFrame(all_rows), use_container_width=True, hide_index=True)
            for source_name, source_text in profile.get("grounding_sources", {}).items():
                st.caption(f"{source_name}: {source_text}")
    return profile


def _first_non_empty(rows: list[dict], default: dict | None = None) -> dict:
    default = default or {}
    for row in rows:
        if row:
            return row
    return default


def _build_aqi_ghg_climate_matrix(
    city: str,
    city_row: pd.Series,
    city_meta: dict,
    aqi_forecast: dict,
    ghg_profile: dict,
    ghg_breakdown: dict,
) -> tuple[list[dict], list[dict], list[tuple[str, float]]]:
    pollutant_rows = []
    for key in ["pm25", "pm10", "no2", "so2", "o3", "co", "nh3", "pb"]:
        val = city_row.get(key)
        if pd.notna(val):
            pollutant_rows.append((key, float(val)))
    pollutant_rows = sorted(pollutant_rows, key=lambda x: x[1], reverse=True)[:4]

    gas_rows = ghg_breakdown.get("gas", []) or []
    sector_rows = ghg_breakdown.get("sector", []) or []
    top_gas = _first_non_empty(gas_rows, {"gas": "co2e_100yr", "co2e_total_ton": 0})
    top_sector = _first_non_empty(sector_rows, {"sector": city_meta.get("primary_air_source", "mixed urban sources"), "co2e_total_ton": 0})
    gas_name = GHG_LABELS.get(str(top_gas.get("gas", "")).lower(), str(top_gas.get("gas", "GHG")).upper())
    sector_name = str(top_sector.get("sector", "mixed urban sources")).replace("-", " ").title()
    dominant_air = AIR_POLLUTANT_LABELS.get(
        str(aqi_forecast.get("dominant_pollutant") or (pollutant_rows[0][0] if pollutant_rows else "pm25")).lower(),
        str(aqi_forecast.get("dominant_pollutant") or "PM2.5").upper(),
    )
    current_aqi = float(city_row.get("aqi", 0) or 0)
    forecast_aqi = float(aqi_forecast.get("predicted_aqi") or current_aqi)
    ghg_pressure = ghg_profile.get("climate_pressure_category", "Not classified")

    risks = [
        {
            "Risk": "Climate-health exposure",
            "AQI signal": f"{dominant_air}; AQI {round(current_aqi, 1)} -> {round(forecast_aqi, 1)}",
            "GHG signal": f"{gas_name} from {sector_name}; pressure {ghg_pressure}",
            "Why it matters": "High particulate/precursor pollution raises health vulnerability while GHG-heavy activity increases heat and cooling-demand stress.",
            "Grounded source": "WHO Air Quality Guidelines; IPCC AR6",
        },
        {
            "Risk": "Urban heat, ozone, and stagnation feedback",
            "AQI signal": "NO2/O3/PM signals indicate combustion and photochemical pollution pathways",
            "GHG signal": f"{sector_name} CO2e locks in warming pressure",
            "Why it matters": "Warming and stagnant episodes can increase ozone formation and trap aerosols, increasing future climate-health risk.",
            "Grounded source": "IPCC AR6; CPCB / NCAP",
        },
        {
            "Risk": "High-emission sector transition risk",
            "AQI signal": f"Local source: {CLIMATE_DRIVERS.get(city_meta.get('primary_air_source', ''), {}).get('label', city_meta.get('primary_air_source', 'mixed sources'))}",
            "GHG signal": f"Top sector: {sector_name}",
            "Why it matters": "The same urban systems causing local air pollution can also be priority decarbonization targets.",
            "Grounded source": "Climate TRACE; IPCC AR6",
        },
    ]
    if str(top_gas.get("gas", "")).lower() in {"ch4", "n2o"} or "waste" in sector_name.lower():
        risks.append(
            {
                "Risk": "Short-lived climate forcer and waste-emissions risk",
                "AQI signal": "NH3/PM/ozone precursor co-pollution can worsen local exposure",
                "GHG signal": f"{gas_name} and {sector_name}",
                "Why it matters": "Methane and nitrous oxide reductions can lower near-term warming pressure and improve waste/agriculture management.",
                "Grounded source": "IPCC AR6; Climate TRACE",
            }
        )

    mitigations = [
        {
            "Priority": "1",
            "Sector": sector_name,
            "Mitigation": "Target the top GHG sector first with electrification, energy efficiency, renewable power procurement, and clean-fuel switching.",
            "AQI benefit": "Reduces combustion-related PM, NO2, SO2, CO, and ozone precursor exposure.",
            "GHG benefit": f"Reduces {gas_name}/CO2e emissions from the main emitting sector.",
            "Grounded source": "IPCC AR6; Climate TRACE",
        },
        {
            "Priority": "2",
            "Sector": "Transport / road dust / construction",
            "Mitigation": "Expand public transport, EV fleets, low-emission zones, road dust control, construction dust enforcement, and freight-route management.",
            "AQI benefit": "Directly targets PM2.5, PM10, NO2, and CO urban exposure.",
            "GHG benefit": "Cuts fuel combustion emissions and supports low-carbon mobility.",
            "Grounded source": "CPCB / NCAP; IPCC AR6",
        },
        {
            "Priority": "3",
            "Sector": "Urban resilience and public health",
            "Mitigation": "Use heat-health alerts, cool roofs, shade corridors, hospital preparedness, and high-AQI advisory triggers during hot/stagnant days.",
            "AQI benefit": "Reduces exposure during the worst pollution-health windows.",
            "GHG benefit": "Efficiency/cooling-demand management lowers indirect power-sector emissions.",
            "Grounded source": "WHO Air Quality Guidelines; IPCC AR6",
        },
    ]
    if "waste" in sector_name.lower() or str(top_gas.get("gas", "")).lower() == "ch4":
        mitigations.insert(
            1,
            {
                "Priority": "2",
                "Sector": "Waste and methane",
                "Mitigation": "Capture landfill methane, improve segregation, composting/biomethanation, and stop open waste burning.",
                "AQI benefit": "Reduces smoke, PM, toxic co-pollutants, and odor/nuisance exposure.",
                "GHG benefit": "Cuts CH4, a high-impact short-lived climate pollutant.",
                "Grounded source": "IPCC AR6; Climate TRACE",
            },
        )
        for idx, row in enumerate(mitigations, start=1):
            row["Priority"] = str(idx)

    return risks, mitigations, pollutant_rows


def render_climate_risk_actions(
    city: str,
    city_row: pd.Series,
    city_meta: dict,
    aqi_forecast: dict,
    days_ahead: int,
    ghg_profile: dict | None = None,
    show_llm: bool = True,
):
    current_aqi = float(city_row.get("aqi", 0) or 0)
    forecast_aqi = float(aqi_forecast.get("predicted_aqi") or predict_aqi(current_aqi))
    ghg_profile = ghg_profile or load_city_ghg_profile(city)
    ghg_breakdown = load_city_ghg_emission_breakdown(city)
    combined_risks, combined_mitigations, pollutant_rows = _build_aqi_ghg_climate_matrix(
        city,
        city_row,
        city_meta,
        aqi_forecast,
        ghg_profile,
        ghg_breakdown,
    )
    sector_impacts = sorted({s for key, _ in pollutant_rows for s in POLLUTANT_TO_SECTORS.get(key, []) if s != "Water Bodies"})
    air_src_label = CLIMATE_DRIVERS.get(city_meta.get("primary_air_source", ""), {}).get("label", city_meta.get("primary_air_source", "Mixed emissions"))
    top_gas = _first_non_empty(ghg_breakdown.get("gas", []) or [], {})
    top_sector = _first_non_empty(ghg_breakdown.get("sector", []) or [], {})

    st.markdown("#### Grounded AQI + GHG Climate Risks and Mitigations")
    st.write(
        f"Current AQI is {round(current_aqi, 1)} ({get_aqi_label(current_aqi)}). "
        f"Projected AQI for the selected horizon is {round(forecast_aqi, 1)} ({get_aqi_label(forecast_aqi)}). "
        f"GHG pressure is {ghg_profile.get('climate_pressure_category', 'not classified')} with top sector "
        f"{str(top_sector.get('sector', 'N/A')).replace('-', ' ').title()} and top gas "
        f"{GHG_LABELS.get(str(top_gas.get('gas', '')).lower(), str(top_gas.get('gas', 'N/A')).upper())}."
    )
    if pollutant_rows:
        st.caption("Highest current air pollutant signals: " + ", ".join(f"{AIR_POLLUTANT_LABELS.get(k, k)}={round(v, 2)}" for k, v in pollutant_rows))
    st.caption(f"Most exposed sectors: {', '.join(sector_impacts) if sector_impacts else 'General urban systems'}")
    st.markdown("##### Combined Climate Risks")
    st.dataframe(pd.DataFrame(combined_risks), use_container_width=True, hide_index=True)
    st.markdown("##### Sustainability Mitigations")
    st.dataframe(pd.DataFrame(combined_mitigations), use_container_width=True, hide_index=True)
    with st.expander("Grounding sources used for this climate risk logic", expanded=False):
        for name, meta in CLIMATE_RISK_GROUNDING.items():
            st.markdown(f"**{name}**")
            st.write(meta["basis"])
            st.caption(meta["url"])
    combined_reasoning = llm_reasoning(
        "climate",
        {
            "city": city,
            "horizon_days": days_ahead,
            "current_aqi": round(current_aqi, 1),
            "current_aqi_category": get_aqi_label(current_aqi),
            "forecast_aqi": round(forecast_aqi, 1),
            "forecast_aqi_category": get_aqi_label(forecast_aqi),
            "dominant_air_pollutants": [
                {"pollutant": AIR_POLLUTANT_LABELS.get(k, k), "value": round(v, 3)}
                for k, v in pollutant_rows
            ],
            "ghg_pressure_category": ghg_profile.get("climate_pressure_category"),
            "top_ghg_gas": top_gas,
            "top_ghg_sector": top_sector,
            "combined_climate_risks": combined_risks,
            "combined_sustainability_mitigations": combined_mitigations,
            "grounding_sources": CLIMATE_RISK_GROUNDING,
            "local_human_action_signal": air_src_label,
            "exposed_sectors": sector_impacts,
            "aqi_model_training": aqi_forecast.get("training_info", {}),
        },
    )
    if show_llm:
        render_reasoning_results("Climate Reasoning", combined_reasoning)
    with st.expander("Sector sustainability solutions", expanded=not compact_mode):
        for sector in (sector_impacts if sector_impacts else ["Healthcare", "Infrastructure", "Energy & Transport"]):
            sec_data = SECTOR_MITIGATIONS.get(sector)
            if sec_data:
                st.markdown(f"**{sector}**")
                for item in sec_data.get("mitigations", []):
                    st.write(f"- {item}")
    return {
        "risks": combined_risks,
        "mitigations": combined_mitigations,
        "reasoning": combined_reasoning,
        "top_gas": top_gas,
        "top_sector": top_sector,
        "pollutants": pollutant_rows,
        "sector_impacts": sector_impacts,
    }


def render_climate_mode_overview(
    city: str,
    city_row: pd.Series,
    city_meta: dict,
    days_ahead: int,
    horizon_label: str,
    compact: bool = True,
):
    aqi_forecast = safe_aqi_forecast(city, days_ahead)
    ghg_profile = load_city_ghg_profile(city)
    ghg_breakdown = load_city_ghg_emission_breakdown(city)
    ghg_forecast = safe_ghg_forecast(city, days_ahead)
    combined_risks, combined_mitigations, pollutant_rows = _build_aqi_ghg_climate_matrix(
        city,
        city_row,
        city_meta,
        aqi_forecast,
        ghg_profile,
        ghg_breakdown,
    )
    top_gas = _first_non_empty(ghg_breakdown.get("gas", []) or [], {})
    top_sector = _first_non_empty(ghg_breakdown.get("sector", []) or [], {})
    current_aqi = float(city_row.get("aqi", 0) or 0)
    forecast_aqi = float(aqi_forecast.get("predicted_aqi") or current_aqi)
    current_category = get_aqi_label(current_aqi)
    forecast_category = get_aqi_label(forecast_aqi)
    gas_label = GHG_LABELS.get(str(top_gas.get("gas", "")).lower(), str(top_gas.get("gas", "GHG")).upper())
    sector_label = str(top_sector.get("sector", "mixed urban sources")).replace("-", " ").title()
    dominant_air = str(aqi_forecast.get("dominant_pollutant") or city_row.get("aqi_dominant_pollutant") or "AQI").upper()
    dominant_air_label = AIR_POLLUTANT_LABELS.get(dominant_air.lower(), dominant_air)

    payload = build_unified_risk_payload(
        city,
        city_row,
        city_meta,
        days_ahead,
        horizon_label,
        aqi_forecast,
        None,
        ghg_forecast,
        ghg_profile,
        None,
    )
    payload["combined_climate_risks"] = combined_risks
    payload["combined_sustainability_mitigations"] = combined_mitigations
    payload["grounding_sources"] = CLIMATE_RISK_GROUNDING
    payload["top_drivers"] = [dominant_air, gas_label, sector_label]
    reasoning = llm_reasoning("climate", payload)

    st.markdown(
        f"""
        <div class="aqi-hero">
            <div class="aqi-hero-kicker">Climate mode</div>
            <div class="aqi-hero-title">Climate Risk in {html_safe(city)}</div>
            <div class="aqi-hero-subtitle">
                Risk and mitigation guidance uses current AQI, forecast AQI, dominant pollutants,
                and greenhouse-gas pressure signals. Forecast horizon: {html_safe(horizon_label)} (~{days_ahead} days).
            </div>
            <div class="aqi-live-strip">
                <div class="aqi-live-pill">
                    <div class="aqi-pill-label">Current AQI</div>
                    <div class="aqi-pill-value" style="color:{get_aqi_color(current_aqi)} !important;">{round(current_aqi, 1)}</div>
                    <div class="aqi-city-meta">{html_safe(current_category)}</div>
                </div>
                <div class="aqi-live-pill">
                    <div class="aqi-pill-label">Forecast AQI</div>
                    <div class="aqi-pill-value" style="color:{get_aqi_color(forecast_aqi)} !important;">{round(forecast_aqi, 1)}</div>
                    <div class="aqi-city-meta">{html_safe(forecast_category)}</div>
                </div>
                <div class="aqi-live-pill">
                    <div class="aqi-pill-label">Dominant Pollutant</div>
                    <div class="aqi-pill-value">{html_safe(dominant_air_label)}</div>
                    <div class="aqi-city-meta">Primary AQI signal</div>
                </div>
                <div class="aqi-live-pill">
                    <div class="aqi-pill-label">Category</div>
                    <div class="aqi-pill-value" style="color:{get_aqi_color(forecast_aqi)} !important;">{html_safe(forecast_category)}</div>
                    <div class="aqi-city-meta">Selected horizon</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_climate_aqi_charts(city, aqi_forecast, days_ahead, horizon_label)

    st.divider()
    render_overview_ghg_aqi_style(
        city,
        ghg_profile,
        ghg_forecast,
        show_rankings=False,
        selector_key_prefix="ghg_climate",
    )

    st.markdown('<div class="overview-section-title">Climate Risks</div>', unsafe_allow_html=True)
    risk_cols = st.columns(3)
    for idx, risk in enumerate(combined_risks[:3]):
        with risk_cols[idx % 3]:
            st.markdown(
                f"""
                <div class="risk-card">
                    <div class="card-title">{html_safe(risk.get('Risk', 'Climate risk'))}</div>
                    <div class="impact-line"><b>AQI signal:</b> {html_safe(risk.get('AQI signal', 'N/A'))}</div>
                    <div class="impact-line"><b>GHG pressure:</b> {html_safe(risk.get('GHG signal', 'N/A'))}</div>
                    <div class="impact-line">{html_safe(risk.get('Why it matters', 'Risk reasoning unavailable.'))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div class="overview-section-title">Sustainability Mitigations</div>', unsafe_allow_html=True)
    mit_cols = st.columns(3)
    for idx, mitigation in enumerate(combined_mitigations[:3]):
        with mit_cols[idx % 3]:
            st.markdown(
                f"""
                <div class="risk-card">
                    <div class="card-title">Priority {html_safe(mitigation.get('Priority', idx + 1))}: {html_safe(mitigation.get('Sector', 'Urban systems'))}</div>
                    <div class="impact-line">{html_safe(mitigation.get('Mitigation', 'Mitigation guidance unavailable.'))}</div>
                    <div class="impact-line"><span class="tag-green">AQI benefit</span> {html_safe(mitigation.get('AQI benefit', 'Reduces exposure.'))}</div>
                    <div class="impact-line"><span class="tag-orange">GHG benefit</span> {html_safe(mitigation.get('GHG benefit', 'Reduces emissions pressure.'))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    return {
        "payload": payload,
        "reasoning": reasoning,
        "risks": combined_risks,
        "mitigations": combined_mitigations,
    }

data = load_data()
agent_artifact = load_dashboard_agent_artifact()

# â”€â”€ CLIMATE PARAMETERS DATABASE â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
CLIMATE_DRIVERS = {
    "vehicles_industry": {"label": "Vehicular & Industrial Emissions", "pollutants": ["PM2.5", "PM10", "NO2", "CO"], "sectors_hit": ["Healthcare", "Infrastructure"]},
    "industry_vehicles": {"label": "Industrial & Transport Pollution", "pollutants": ["PM2.5", "PM10", "SO2", "NO2"], "sectors_hit": ["Healthcare", "Farming"]},
    "industrial": {"label": "Industrial Cluster Emissions", "pollutants": ["PM2.5", "SO2", "Heavy Metals"], "sectors_hit": ["Farming", "Healthcare", "Water Bodies"]},
    "brick_kilns_waste": {"label": "Brick Kilns & Open Waste Burning", "pollutants": ["PM2.5", "PM10", "Black Carbon"], "sectors_hit": ["Farming", "Healthcare"]},
    "crop_burning_vehicles": {"label": "Crop Residue & Vehicular Emissions", "pollutants": ["PM2.5", "PM10", "CO", "O3"], "sectors_hit": ["Farming", "Healthcare", "Infrastructure"]},
    "thermal_power": {"label": "Thermal Power & Coal", "pollutants": ["SO2", "Fly Ash", "Mercury"], "sectors_hit": ["Farming", "Water Bodies", "Healthcare"]},
    "untreated_sewage": {"label": "Untreated Sewage Discharge", "pollutants": ["BOD", "Fecal Coliforms", "Ammonia"], "sectors_hit": ["Water Bodies", "Healthcare", "Farming"]},
    "industrial_effluent": {"label": "Industrial Effluent Discharge", "pollutants": ["Heavy Metals", "Chromium", "BOD"], "sectors_hit": ["Water Bodies", "Farming", "Healthcare"]},
    "sugar_distillery": {"label": "Sugar & Distillery Waste", "pollutants": ["BOD", "COD", "Organic Load"], "sectors_hit": ["Farming", "Water Bodies"]},
    "tannery_effluent": {"label": "Tannery Effluent (Chromium)", "pollutants": ["Chromium-VI", "TDS", "BOD"], "sectors_hit": ["Healthcare", "Farming", "Water Bodies"]},
}

SECTOR_MITIGATIONS = {
    "Farming": {
        "icon": "ðŸŒ¾",
        "climate_risks": "Soil degradation from polluted irrigation water, crop yield loss due to ground-level ozone, heat stress on crops reducing wheat/rice output by 10-25% under +2C.",
        "current_impact": "Contaminated river water used for irrigation introduces heavy metals into food chain. Air pollution reduces photosynthesis efficiency.",
        "predicted_impact": "Under +2.0C warming: 15-30% decline in Rabi crop yields, increased pest outbreaks, groundwater depletion accelerates.",
        "mitigations": [
            "Precision drip irrigation to reduce contaminated flood-irrigation",
            "Crop residue management machinery (Happy Seeder) to eliminate stubble burning", 
            "Climate-resilient seed varieties (drought/heat tolerant)",
            "Soil health cards + organic farming transition incentives",
            "Solar-powered micro-irrigation systems"
        ]
    },
    # ... (Healthcare, Infrastructure, Water Bodies, Energy & Transport data)
    "Healthcare": {
        "icon": "ðŸ¥",
        "climate_risks": "Respiratory disease burden from PM2.5 exposure, waterborne diseases from contaminated rivers, heat-related mortality in vulnerable populations.",
        "current_impact": "High AQI causes 30-40% increase in respiratory admissions. Contaminated water leads to diarrheal outbreaks especially in children under 5.",
        "predicted_impact": "Under +2.0C warming: 20% rise in vector-borne diseases (dengue, malaria), heat stroke emergencies double, antibiotic resistance increases.",
        "mitigations": [
            "Air quality early warning system linked to hospital preparedness",
            "Community water purification plants at ward level",
            "Heat action plans with cooling shelters for vulnerable populations",
            "Telemedicine infrastructure for rural climate-health monitoring",
            "Urban green corridors to reduce heat island effect near hospitals"
        ]
    },
    "Infrastructure": {
        "icon": "ðŸ—ï¸",
        "climate_risks": "Urban flooding from extreme rainfall events, road/bridge deterioration from heat expansion, power grid overload during heat waves.",
        "current_impact": "Poor drainage systems compound flood risk. Construction dust adds 15-20% to local PM10. Unplanned urbanization increases impervious surfaces.",
        "predicted_impact": "Under +2.0C warming: 40% increase in extreme rainfall events, urban heat island intensifies by 2-4C, infrastructure lifespan reduced by 15-20%.",
        "mitigations": [
            "Sponge City infrastructure (permeable pavements, rain gardens)",
            "Green building codes mandating energy efficiency standards",
            "Climate-resilient urban drainage (50-year flood design standard)",
            "District cooling systems to reduce AC energy demand",
            "Electric public transit corridors with dedicated bus lanes"
        ]
    },
    "Water Bodies": {
        "icon": "ðŸŒŠ",
        "climate_risks": "River flow reduction from glacial melt changes, eutrophication from warm water + sewage, dissolved oxygen collapse killing aquatic life.",
        "current_impact": "BOD levels exceed safe limits causing fish kills. Fecal coliform counts make rivers unsafe for any contact. Industrial Chromium contamination in select stretches.",
        "predicted_impact": "Under +2.0C warming: 30% reduction in dry-season river flows, algal blooms intensify, groundwater recharge drops significantly.",
        "mitigations": [
            "Zero Liquid Discharge (ZLD) mandate for riverside industries",
            "Decentralized Sewage Treatment Plants (STPs) at drain-level",
            "Constructed wetlands for natural water purification",
            "Real-time water quality monitoring with IoT sensors",
            "Riverfront buffer zones (no-construction within 200m)"
        ]
    },
    "Energy & Transport": {
        "icon": "âš¡",
        "climate_risks": "Fossil fuel dependency driving emissions feedback loop, grid instability from extreme weather, transport sector as #1 urban emission source.",
        "current_impact": "Coal-based power contributes to SO2 and fly ash pollution. Diesel vehicles dominate freight and public transit.",
        "predicted_impact": "Under +2.0C warming: Cooling demand increases 30-50%, grid stress during heat waves, fossil fuel costs rise with carbon pricing.",
        "mitigations": [
            "Rooftop solar mandates for commercial and government buildings",
            "Electric vehicle fleet transition for public buses",
            "Smart grid infrastructure with battery storage",
            "Last-mile EV logistics hubs for freight decarbonization",
            "Compressed Natural Gas (CNG) transition for remaining ICE fleet"
        ]
    }
}

# â”€â”€ SIDEBAR â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
with st.sidebar:
    st.markdown("## ðŸŒ MAICRAS-India")
    st.caption("Multi-Agent Climate Risk & Sustainability System")
    st.divider()
    
    if st.button("ðŸ”„ Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    st.divider()
    compact_mode = st.toggle("Compact View", value=True, help="Show summary first and collapse dense analysis blocks.")
    st.caption("Tip: Turn off compact view for full analytics tables and detailed panels.")
    st.session_state.setdefault("gemini_model_choice", "gemini-3.1-flash-lite")


# â”€â”€ MAIN CONTENT â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if not data:
    st.warning("No scan data found. Run `python main.py` first to generate climate data.")
    st.stop()

df = pd.DataFrame(data['city_rankings'])
if not df.empty and isinstance(df['composite'].iloc[0], dict):
    df['composite'] = df['composite'].apply(lambda x: x.get('composite_risk', 0))

if not df.empty:
    df["air_source"] = df.apply(lambda r: _fallback_source(r, "air_source", "air"), axis=1)
    df["aqi_dominant_pollutant"] = df.apply(lambda r: _fallback_pollutant(r, "aqi_dominant_pollutant", "aqi_top_pollutants", "pm25"), axis=1)

df['lat'] = df['city'].apply(lambda x: CITIES.get(x, {}).get('lat', 28.6))
df['lon'] = df['city'].apply(lambda x: CITIES.get(x, {}).get('lon', 77.2))
df['aqi_label'] = df['aqi'].apply(get_aqi_label)

default_city = df.sort_values("aqi", ascending=False).iloc[0]["city"]
city_options = df["city"].tolist()
with st.sidebar:
    st.divider()
    st.markdown("**Decision Controls**")
    active_city = st.selectbox(
        "City",
        city_options,
        index=city_options.index(default_city) if default_city in city_options else 0,
        key="global_city",
    )
    active_unit = st.selectbox("Forecast Horizon", ["Days", "Weeks", "Months"], index=1, key="global_horizon_unit")
    active_value = st.slider(
        "Forecast Length",
        1,
        24 if active_unit == "Months" else 52 if active_unit == "Weeks" else 180,
        4,
        key="global_horizon_value",
    )
    active_days = horizon_to_days(active_unit, int(active_value))
    st.caption(f"Using {active_city} for all pages | {active_value} {active_unit} (~{active_days} days)")

active_row = df[df["city"] == active_city].iloc[0]
active_meta = CITIES.get(active_city, {})
active_agent_packet = load_dashboard_agent_city_packet(active_city, active_days, f"{active_value} {active_unit}")
agent_air_current = active_agent_packet.get("aqi", {}).get("current", {}) if active_agent_packet else {}
agent_weather_current = active_agent_packet.get("weather", {}).get("current", {}) if active_agent_packet else {}
live_air = {
    "available": bool(agent_air_current.get("is_realtime")),
    "source": agent_air_current.get("source"),
    "timestamp": agent_air_current.get("date"),
    "aqi": agent_air_current.get("aqi"),
    "category": agent_air_current.get("category"),
    "dominant_pollutant": agent_air_current.get("dominant_pollutant"),
    "pollutants": agent_air_current.get("pollutants", {}),
}
live_weather_values = agent_weather_current.get("variables", {})
live_weather = {
    "available": bool(agent_weather_current.get("is_realtime")),
    "source": agent_weather_current.get("source"),
    "timestamp": agent_weather_current.get("date"),
    **live_weather_values,
    **agent_weather_current.get("classification", {}),
}

if not live_air.get("available"):
    live_air = fetch_realtime_air_quality(active_city)
if not live_weather.get("available"):
    live_weather = fetch_realtime_weather(active_city)

if live_air.get("available"):
    active_row = active_row.copy()
    active_row["aqi"] = live_air.get("aqi", active_row.get("aqi"))
    active_row["aqi_dominant_pollutant"] = live_air.get("dominant_pollutant") or active_row.get("aqi_dominant_pollutant")
    active_row["air_source"] = live_air.get("source")
    active_row["aqi_current_is_realtime"] = True
    active_row["aqi_timestamp"] = live_air.get("timestamp")
    for pollutant_key, pollutant_value in live_air.get("pollutants", {}).items():
        active_row[pollutant_key] = pollutant_value
    df.loc[df["city"] == active_city, "aqi"] = active_row["aqi"]
    df.loc[df["city"] == active_city, "aqi_label"] = get_aqi_label(float(active_row["aqi"]))
    df.loc[df["city"] == active_city, "air_source"] = live_air.get("source")
    df.loc[df["city"] == active_city, "aqi_dominant_pollutant"] = active_row["aqi_dominant_pollutant"]

st.markdown("# MAICRAS-India: Climate Risk & Sustainability Explorer")
st.caption(f"Last Updated: {data['summary'].get('timestamp', 'N/A')} | Covering {len(df)} Cities")
if live_air.get("available") or live_weather.get("available"):
    st.caption(
        f"Realtime selected-city layer: "
        f"AQI={live_air.get('source', 'unavailable')} @ {live_air.get('timestamp', 'N/A')} | "
        f"Weather={live_weather.get('source', 'unavailable')} @ {live_weather.get('timestamp', 'N/A')}"
    )
else:
    st.warning(
        "Realtime APIs are not reachable for the selected city right now. "
        "Dashboard is falling back to stored historical/forecast data."
    )

tab_overview, tab_weather, tab_climate, tab_deepdive, tab_sectors = st.tabs([
    "National Overview", "Weather Mode", "Climate Mode", "City Deep-Dive", "Sectoral Mitigations"
])

with tab_overview:
    overview_aqi_forecast = safe_aqi_forecast(active_city, active_days)
    overview_weather_forecast = safe_weather_forecast(active_city, active_days)
    overview_ghg_profile = load_city_ghg_profile(active_city)
    overview_ghg_forecast = safe_ghg_forecast(active_city, active_days)

    current_aqi = float(active_row.get("aqi", 0) or 0)
    future_aqi = float(overview_aqi_forecast.get("predicted_aqi") or current_aqi)
    weather_risk = overview_weather_forecast.get("weather_risk", "Unavailable") if overview_weather_forecast.get("available") else "Unavailable"
    current_weather_view = live_weather if live_weather.get("available") else {}
    climate_category = overview_ghg_profile.get("climate_pressure_category", "Unavailable") if overview_ghg_profile.get("available") else "Unavailable"
    ghg_future = overview_ghg_forecast.get("predicted_emissions_ton") if overview_ghg_forecast.get("available") else None
    aqi_confidence = "High" if overview_aqi_forecast.get("available") else "Pending"
    weather_confidence = "High" if overview_weather_forecast.get("available") else "Pending"
    ghg_confidence = "Medium" if overview_ghg_forecast.get("available") else "Pending"

    dominant_pollutant = str(overview_aqi_forecast.get("dominant_pollutant", active_row.get("aqi_dominant_pollutant", "N/A"))).upper()
    pollutant_chips = []
    for key in ["pm25", "pm10", "no2", "so2", "o3", "co", "nh3"]:
        value = active_row.get(key)
        if not _is_missing(value):
            pollutant_chips.append(
                f'<span class="pollutant-chip">{AIR_POLLUTANT_LABELS.get(key, key.upper())}: {round(float(value), 2)}</span>'
            )
    chips_html = "".join(pollutant_chips) or '<span class="pollutant-chip">Pollutants updating</span>'
    live_time = active_row.get("aqi_timestamp", data["summary"].get("timestamp", "N/A"))
    current_temp = current_weather_view.get("temperature_2m", "N/A")
    current_humidity = current_weather_view.get("relative_humidity_2m", "N/A")

    st.markdown(f"""
    <div class="aqi-hero">
        <div class="aqi-hero-kicker">India air quality, weather and climate risk monitor</div>
        <div class="aqi-hero-title">Air Quality Index in {active_city}</div>
        <div class="aqi-hero-subtitle">
            Realtime AQI and weather for the selected city, with ML forecasts and Gemini reasoning for weather risk,
            climate pressure, and sustainability mitigation planning.
        </div>
        <div class="aqi-live-strip">
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Current AQI</div>
                <div class="aqi-pill-value" style="color:{get_aqi_color(current_aqi)} !important;">{round(current_aqi, 1)}</div>
                <div class="aqi-city-meta">{get_aqi_label(current_aqi)}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Forecast AQI</div>
                <div class="aqi-pill-value">{round(future_aqi, 1)}</div>
                <div class="aqi-city-meta">{get_aqi_label(future_aqi)} | {active_value} {active_unit}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Dominant Pollutant</div>
                <div class="aqi-pill-value">{dominant_pollutant}</div>
                <div class="aqi-city-meta">{active_row.get('air_source', 'stored')}</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">Weather Now</div>
                <div class="aqi-pill-value">{current_temp} C</div>
                <div class="aqi-city-meta">Humidity {current_humidity}%</div>
            </div>
            <div class="aqi-live-pill">
                <div class="aqi-pill-label">GHG Pressure</div>
                <div class="aqi-pill-value">{climate_category}</div>
                <div class="aqi-city-meta">Score {overview_ghg_profile.get('climate_pressure_score', 'N/A')}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f'<div class="pollutant-chip-row">{chips_html}</div>', unsafe_allow_html=True)
    st.caption(f"Live AQI timestamp: {live_time} | Weather risk: {weather_risk} | Model confidence: AQI {aqi_confidence}, Weather {weather_confidence}, GHG {ghg_confidence}")

    st.markdown('<div class="overview-section-title">India AQI Map and Most Polluted Cities</div>', unsafe_allow_html=True)
    map_col, rank_col = st.columns([1.35, 0.85])
    with map_col:
        fig_map = px.scatter_mapbox(
            df, lat="lat", lon="lon", size="composite", color="aqi_label",
            color_discrete_map={
                "Good": "#16a34a", "Moderate": "#eab308", "Poor": "#ea580c",
                "Unhealthy": "#dc2626", "Severe": "#991b1b", "Hazardous": "#4c1d95"
            },
            hover_name="city", hover_data=["aqi", "composite"], size_max=18, zoom=4.2, height=430
        )
        fig_map.update_layout(mapbox_style="carto-positron", margin={"r": 0, "t": 0, "l": 0, "b": 0}, paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_map, use_container_width=True)
    with rank_col:
        ranking = df.sort_values("aqi", ascending=False).head(12).copy()
        ranking["Rank"] = range(1, len(ranking) + 1)
        ranking["AQI"] = ranking["aqi"].round(1)
        ranking["Category"] = ranking["aqi_label"]
        ranking["Dominant"] = ranking["aqi_dominant_pollutant"].astype(str).str.upper()
        st.dataframe(
            ranking[["Rank", "city", "state", "AQI", "Category", "Dominant"]],
            use_container_width=True,
            hide_index=True,
        )

    st.markdown('<div class="overview-section-title">Major City AQI Cards</div>', unsafe_allow_html=True)
    city_cards = df.sort_values("aqi", ascending=False).head(8)
    for start in range(0, len(city_cards), 4):
        cols = st.columns(4)
        for col, (_, row) in zip(cols, city_cards.iloc[start:start + 4].iterrows()):
            value = float(row.get("aqi", 0) or 0)
            with col:
                st.markdown(f"""
                <div class="aqi-city-card">
                    <div class="aqi-city-name">{row.get('city')}</div>
                    <div class="aqi-city-meta">{row.get('state')}</div>
                    <div class="aqi-city-value" style="color:{get_aqi_color(value)} !important;">{round(value, 1)}</div>
                    <div class="aqi-city-meta">{get_aqi_label(value)} | {str(row.get('aqi_dominant_pollutant', 'N/A')).upper()}</div>
                </div>
                """, unsafe_allow_html=True)

    st.divider()
    render_overview_weather_aqi_style(active_city, overview_weather_forecast, live_weather)


with tab_weather:
    st.markdown("### Weather Mode: Current Trends, Future Weather Risks, and Mitigations")
    st.caption(f"{active_city} | {active_value} {active_unit} (~{active_days} days). Current values use realtime API when reachable; forecasts use stored city weather history.")
    render_weather_analytics(active_city, active_days, compact=compact_mode, live_weather=live_weather)

with tab_climate:
    st.markdown("### Climate Risk and Mitigation")
    st.caption("AQI trends, GHG analytics, climate risks, and sustainability mitigations for the selected city.")
    render_climate_mode_overview(
        active_city,
        active_row,
        active_meta,
        active_days,
        f"{active_value} {active_unit}",
        compact=compact_mode,
    )

with tab_deepdive:
    selected_city = active_city
    city_row = df[df['city'] == selected_city].iloc[0]
    city_meta = CITIES.get(selected_city, {})
    ai_insight = next((i for i in data.get('ai_insights', []) if i['city'] == selected_city), {})

    st.markdown(f"### {selected_city}, {city_row['state']}")
    aqi_now = int(city_row['aqi'])
    aqi_pred = predict_aqi(aqi_now)
    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Current AQI", aqi_now, get_aqi_label(aqi_now))
    d2.metric("+2C Stress AQI", aqi_pred, delta=aqi_pred - aqi_now)
    d3.metric("Air Data Source", city_row.get("air_source", "N/A"))
    d4.metric("Dominant Pollutant", str(city_row.get("aqi_dominant_pollutant", "N/A")).upper())

    st.markdown("#### Fetched Air Pollutants")
    air_cols = ["pm25", "pm10", "no2", "so2", "o3", "co", "nh3", "pb"]
    air_pairs = [(AIR_POLLUTANT_LABELS[c], city_row.get(c)) for c in air_cols if pd.notna(city_row.get(c))]
    if air_pairs:
        fig_air_feat = px.bar(x=[p[0] for p in air_pairs], y=[p[1] for p in air_pairs], labels={"x": "Pollutant", "y": "Observed Value"}, title="AQI Pollutant Feature Values")
        fig_air_feat.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#f8fafc", font=dict(color="#1e293b"))
        st.plotly_chart(fig_air_feat, use_container_width=True)

    st.markdown("#### Risk Assessment and Recommendation")
    r1, r2, r3 = st.columns(3)
    r1.markdown(f"""
    <div class="risk-card"><div class="card-title">Current Risk Level</div>
    <div class="impact-line" style="font-size:2em; color:{get_aqi_color(aqi_now)} !important;">{get_aqi_label(aqi_now)}</div>
    <div class="impact-line">Composite Score: {city_row['composite']}%</div>
    <div class="impact-line">Vulnerability Index: {city_row['vulnerability']:.3f}</div></div>
    """, unsafe_allow_html=True)
    r2.markdown(f"""
    <div class="risk-card"><div class="card-title">Active Alerts</div>
    <div class="impact-line"><span class="tag-red">Air Alerts:</span> {city_row.get('air_alerts', 0)}</div>
    <div class="impact-line">Risk Nexus: {dashboard_safe_text(ai_insight.get('nexus', 'Assessing...'), 'AQI, weather, and GHG risk assessment')}</div></div>
    """, unsafe_allow_html=True)
    r3.markdown(f"""
    <div class="risk-card"><div class="card-title">AI Recommendation</div>
    <div class="impact-line">{dashboard_safe_text(ai_insight.get('recommendation', 'Generating strategy...'))}</div>
    <div class="impact-line" style="margin-top:10px;"><span class="tag-green">Evidence:</span> {dashboard_safe_text(ai_insight.get('evidence', 'CPCB Knowledge Base'), 'CPCB / Climate TRACE / Open-Meteo data sources')}</div></div>
    """, unsafe_allow_html=True)

    adv = estimate_advanced_indicators(selected_city, city_row, city_meta)
    st.markdown("#### Advanced Air and Climate Indicators")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Ammonia NH3 (ug/m3)", adv["nh3"])
    a2.metric("Lead Pb (ug/m3)", adv["pb"])
    a3.metric("IGP Inversion Multiplier", adv["inversion_multiplier"])
    a4.metric("IGP Stagnation Coefficient", adv["stagnation_coefficient"])
    b1, b2 = st.columns(2)
    b1.metric("Monsoon Seasonality Index", adv["monsoon_index"], delta=adv["season"])
    b2.metric("AQI Category", get_aqi_label(aqi_now))

with tab_sectors:
    sel_city_sec = active_city
    city_row_sec = df[df['city'] == sel_city_sec].iloc[0]
    st.markdown(f"### Sectoral Climate Impact and Sustainability Mitigations: {sel_city_sec}")
    st.caption("Sector risks are driven by AQI pollutants, weather stress, and GHG climate forcing.")
    all_sectors = [s for s in SECTOR_MITIGATIONS.keys() if s != "Water Bodies"]
    selected_sectors = st.multiselect("Filter Sectors", all_sectors, default=["Farming", "Healthcare", "Infrastructure"])
    for sector in selected_sectors:
        sec_data = SECTOR_MITIGATIONS[sector]
        aqi_val = int(city_row_sec['aqi'])
        label = get_aqi_label(aqi_val)
        mitigation_html = "".join([f"<li class='impact-line'>{m}</li>" for m in sec_data['mitigations']])
        st.markdown(f"""
        <div class="sector-box">
            <div class="sector-name">{sector} <span class="tag-orange" style="background:{get_aqi_color(aqi_val)}; color:white !important;">[{label}]</span></div>
            <div class="impact-line"><b>Climate Risks:</b> {sec_data['climate_risks']}</div>
            <div class="impact-line"><span class="tag-orange">Current Impact ({sel_city_sec}):</span> {sec_data['current_impact']}</div>
            <div class="impact-line"><span class="tag-red">Predicted Impact (+2.0C):</span> {sec_data['predicted_impact']}</div>
            <div class="impact-line" style="margin-top:12px;"><span class="tag-green">Sustainability Mitigations:</span></div>
            <ul>{mitigation_html}</ul>
        </div>
        """, unsafe_allow_html=True)

st.divider()
st.caption("MAICRAS-India v3.0 | AQI + Weather + GHG Climate Risk Assessment")
