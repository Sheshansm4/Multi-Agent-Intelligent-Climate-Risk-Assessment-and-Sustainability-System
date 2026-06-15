# -----------------------------------------------------------------------------
# MAICRAS-India  |  utils/helpers.py
# Shared utility functions — AQI calc, risk scoring, logging
# -----------------------------------------------------------------------------

import math
import logging
from datetime import datetime
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


# -- AQI sub-index calculation (CPCB method) -----------------------------------
# Each pollutant has its own breakpoint table; the highest sub-index = AQI

AQI_BREAKPOINTS = {
    # pollutant: [(Clo, Chi, Ilo, Ihi), ...]
    "pm25": [
        (0,    30,   0,   50),
        (30,   60,   51,  100),
        (60,   90,   101, 200),
        (90,   120,  201, 300),
        (120,  250,  301, 400),
        (250,  500,  401, 500),
    ],
    "pm10": [
        (0,    50,   0,   50),
        (50,   100,  51,  100),
        (100,  250,  101, 200),
        (250,  350,  201, 300),
        (350,  430,  301, 400),
        (430,  600,  401, 500),
    ],
    "no2": [
        (0,    40,   0,   50),
        (40,   80,   51,  100),
        (80,   180,  101, 200),
        (180,  280,  201, 300),
        (280,  400,  301, 400),
        (400,  800,  401, 500),
    ],
    "so2": [
        (0,    40,   0,   50),
        (40,   80,   51,  100),
        (80,   380,  101, 200),
        (380,  800,  201, 300),
        (800,  1600, 301, 400),
        (1600, 2100, 401, 500),
    ],
    "o3": [
        (0,    50,   0,   50),
        (50,   100,  51,  100),
        (100,  168,  101, 200),
        (168,  208,  201, 300),
        (208,  748,  301, 400),
        (748,  1000, 401, 500),
    ],
    "co": [
        (0,    1,    0,   50),
        (1,    2,    51,  100),
        (2,    10,   101, 200),
        (10,   17,   201, 300),
        (17,   34,   301, 400),
        (34,   50,   401, 500),
    ],
    "nh3": [
        (0,    200,  0,   50),
        (200,  400,  51,  100),
        (400,  800,  101, 200),
        (800,  1200, 201, 300),
        (1200, 1800, 301, 400),
        (1800, 2400, 401, 500),
    ],
    "pb": [
        (0.0,  0.5,  0,   50),
        (0.5,  1.0,  51,  100),
        (1.0,  2.0,  101, 200),
        (2.0,  3.0,  201, 300),
        (3.0,  3.5,  301, 400),
        (3.5,  5.0,  401, 500),
    ],
}

AQI_POLLUTANT_ALIASES = {
    "pm2_5": "pm25",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
    "carbon_monoxide": "co",
    "ammonia": "nh3",
}


def normalize_aqi_pollutant_id(pollutant: str) -> str:
    """Normalize API-specific AQ pollutant names to CPCB calculator keys."""
    key = (pollutant or "").lower()
    return AQI_POLLUTANT_ALIASES.get(key, key)


def calculate_sub_index(pollutant: str, concentration: float) -> Optional[float]:
    """
    Calculate the AQI sub-index for a single pollutant.
    Uses the CPCB linear interpolation formula.
    Returns None if concentration is out of range or pollutant unknown.
    """
    pollutant_key = normalize_aqi_pollutant_id(pollutant)
    breakpoints = AQI_BREAKPOINTS.get(pollutant_key)
    if breakpoints is None:
        return None

    for (c_lo, c_hi, i_lo, i_hi) in breakpoints:
        if c_lo <= concentration <= c_hi:
            # Linear interpolation: I = ((I_hi - I_lo)/(C_hi - C_lo)) * (C - C_lo) + I_lo
            sub_index = ((i_hi - i_lo) / (c_hi - c_lo)) * (concentration - c_lo) + i_lo
            return round(sub_index, 2)

    # Concentration exceeds max breakpoint — cap at 500
    return 500.0


def calculate_aqi(pollutant_readings: dict) -> dict:
    """
    Calculate composite AQI from multiple pollutant readings.
    Returns sub-indices for each pollutant + dominant pollutant + composite AQI.

    Args:
        pollutant_readings: {"pm25": 85.0, "pm10": 120.0, "no2": 40.0, ...}

    Returns:
        {
          "aqi": 210,
          "category": "Poor",
          "color": "red",
          "dominant_pollutant": "pm25",
          "sub_indices": {"pm25": 210, "pm10": 150, ...}
        }
    """
    sub_indices = {}

    for pollutant, concentration in pollutant_readings.items():
        if concentration is not None and not math.isnan(concentration):
            pollutant_key = normalize_aqi_pollutant_id(pollutant)
            if pollutant_key == "co":
                concentration = concentration / 1000.0 if concentration > 50 else concentration
            idx = calculate_sub_index(pollutant_key, concentration)
            if idx is not None:
                sub_indices[pollutant_key] = idx

    if not sub_indices:
        return {"aqi": None, "category": "Insufficient Data", "color": "gray",
                "dominant_pollutant": None, "sub_indices": {}}

    aqi_value      = max(sub_indices.values())
    dominant       = max(sub_indices, key=sub_indices.get)
    category, color = _aqi_label(aqi_value)

    return {
        "aqi": round(aqi_value),
        "category": category,
        "color": color,
        "dominant_pollutant": dominant,
        "sub_indices": sub_indices,
    }


def _aqi_label(aqi: float) -> tuple[str, str]:
    buckets = [
        (50,  "Good",          "green"),
        (100, "Satisfactory",  "yellow"),
        (200, "Moderate",      "orange"),
        (300, "Poor",          "red"),
        (400, "Very Poor",     "purple"),
        (500, "Severe",        "maroon"),
    ]
    for limit, label, color in buckets:
        if aqi <= limit:
            return label, color
    return "Severe+", "black"


# -- Water Quality Index (WQI) — weighted parameter method --------------------

WATER_WEIGHTS = {
    "do":              0.16,
    "bod":             0.16,
    "fecal_coliforms": 0.12,
    "ph":              0.08,
    "nitrate":         0.08,
    "tds":             0.08,
    "chromium":        0.07,
    "arsenic":         0.05,
    "fluoride":        0.05,
    "total_nitrogen":  0.08,
    "cadmium":         0.07,
}

WATER_IDEAL  = {"do": 14.6, "bod": 0, "fecal_coliforms": 0, "ph": 7.0,
                "nitrate": 0, "tds": 0, "chromium": 0, "arsenic": 0, "fluoride": 0,
                "total_nitrogen": 0, "cadmium": 0}

WATER_LIMITS_MAX = {"do": 14.6, "bod": 30, "fecal_coliforms": 100000, "ph": 14,
                    "nitrate": 100, "tds": 3000, "chromium": 2.0,
                    "arsenic": 0.5, "fluoride": 10.0, "total_nitrogen": 20.0,
                    "cadmium": 0.01}


def calculate_wqi(water_readings: dict) -> dict:
    """
    Calculate a 0–100 Water Quality Index (higher = worse).
    Returns score, category, and per-parameter sub-scores.

    Args:
        water_readings: {"do": 1.2, "bod": 28.0, "ph": 7.8, ...}
    """
    weighted_sum = 0.0
    total_weight = 0.0
    sub_scores   = {}

    for param, weight in WATER_WEIGHTS.items():
        val = water_readings.get(param)
        if val is None:
            continue

        ideal = WATER_IDEAL[param]
        max_v = WATER_LIMITS_MAX[param]

        # Normalise: 0 = ideal, 100 = critical max
        if param == "do":
            # DO is inverted — higher is better
            normalised = max(0, (ideal - val) / ideal) * 100
        else:
            if max_v == 0:
                normalised = 0
            else:
                normalised = min(100, ((val - ideal) / (max_v - ideal)) * 100)

        sub_scores[param] = round(normalised, 2)
        weighted_sum      += normalised * weight
        total_weight      += weight

    if total_weight == 0:
        return {"wqi": None, "category": "Insufficient Data", "sub_scores": {}}

    wqi   = round(weighted_sum / total_weight, 2)
    label = _wqi_label(wqi)

    return {"wqi": wqi, "category": label, "sub_scores": sub_scores}


def _wqi_label(wqi: float) -> str:
    if wqi <= 25:  return "Excellent"
    if wqi <= 50:  return "Good"
    if wqi <= 65:  return "Poor"
    if wqi <= 80:  return "Very Poor"
    return "Unfit for Use"


# -- Combined risk score --------------------------------------------------------

def composite_city_risk(aqi: float, wqi: float,
                        population: int = 1,
                        vulnerability_score: float = 0.5) -> dict:
    """
    Compute a 0–100 composite climate-pollution risk score for a city.
    Weights: air 40%, water 30%, vulnerability 20%, population pressure 10%.
    """
    air_score  = min(100, (aqi / 500) * 100)
    water_score = min(100, wqi)
    pop_score  = min(100, math.log10(max(population, 1)) / math.log10(40_000_000) * 100)

    composite = (
        air_score          * 0.40 +
        water_score        * 0.30 +
        vulnerability_score * 100 * 0.20 +
        pop_score          * 0.10
    )
    composite = round(min(100, composite), 2)

    if composite <= 30:   level = "Low"
    elif composite <= 55: level = "Moderate"
    elif composite <= 75: level = "High"
    else:                 level = "Critical"

    return {
        "composite_risk": composite,
        "risk_level": level,
        "breakdown": {
            "air_component":           round(air_score * 0.40, 2),
            "water_component":         round(water_score * 0.30, 2),
            "vulnerability_component": round(vulnerability_score * 100 * 0.20, 2),
            "population_component":    round(pop_score * 0.10, 2),
        },
    }


def timestamp_now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
