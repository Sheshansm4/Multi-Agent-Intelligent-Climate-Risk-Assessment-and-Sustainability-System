# -----------------------------------------------------------------------------
# MAICRAS-India  |  agents/aqi_monitor_agent.py
#
# AQI Monitor Agent
# -----------------
# Responsibilities:
#   1. Fetch real-time AQI data from CPCB CAAQMS API / fallback to Open AQ
#   2. Calculate per-pollutant sub-indices and composite AQI (CPCB method)
#   3. Detect spikes and trigger tiered alerts
#   4. Identify dominant pollution source per city per season
#   5. Estimate health impact (excess mortality, DALY) per city
#   6. Return structured CityAirReport for the Orchestrator
#
# Data sources:
#   Primary  : CPCB CAAQMS  - https://app.cpcbccr.com/caaqms/
#   Secondary: OpenAQ API v3 - https://api.openaq.io/v3/
#   Tertiary : WAQI API      - https://aqicn.org/api/
# -----------------------------------------------------------------------------

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional

import requests

# Internal imports
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config.cities import CITIES, AIR_LIMITS, get_aqi_category
from utils.helpers   import (calculate_aqi, composite_city_risk,
                              get_logger, timestamp_now)
from utils.satellite_fetcher import SatelliteFetcher
from knowledge_base.kb_engine import KnowledgeEngine

logger = get_logger("AQIMonitorAgent")


# -- Data models ---------------------------------------------------------------

@dataclass
class PollutantReading:
    """Raw sensor readings for a single city at a point in time."""
    city:        str
    timestamp:   str
    pm25:        Optional[float] = None   # µg/m³
    pm10:        Optional[float] = None   # µg/m³
    no2:         Optional[float] = None   # µg/m³
    so2:         Optional[float] = None   # µg/m³
    o3:          Optional[float] = None   # µg/m³
    co:          Optional[float] = None   # mg/m³
    nh3:         Optional[float] = None   # µg/m³  — agricultural/crop burning (CPCB NAAQS)
    pb:          Optional[float] = None   # µg/m³  — industrial heavy metal (CPCB NAAQS)
    source:      str = "cpcb"
    data_quality: str = "good"            # good | estimated | missing


@dataclass
class AlertEvent:
    """Triggered when AQI or individual pollutant crosses a threshold."""
    city:           str
    timestamp:      str
    alert_type:     str          # aqi_severe | pm25_spike | no2_high | etc.
    severity:       str          # warning | critical | emergency
    value:          float
    threshold:      float
    message:        str
    recommended_action: str


@dataclass
class HealthImpact:
    """Estimated health burden from current pollution levels."""
    city:                    str
    population:              int
    pm25_concentration:      float
    excess_mortality_annual: float   # deaths/year attributable to PM2.5
    daly_lost_annual:        float   # disability-adjusted life years
    children_at_risk:        int     # population < 15 yrs in high-exposure zone
    respiratory_burden_pct:  float   # % pop likely experiencing respiratory symptoms


@dataclass
class CityAirReport:
    """Complete air quality report for one city - output to Orchestrator."""
    city:               str
    state:              str
    timestamp:          str
    readings:           PollutantReading
    aqi:                int
    aqi_category:       str
    dominant_pollutant: str
    sub_indices:        dict
    primary_source:     str
    seasonal_source:    str          # source dominant this season
    alerts:             list[AlertEvent] = field(default_factory=list)
    health_impact:      Optional[HealthImpact] = None
    trend_24h:          str = "stable"   # improving | worsening | stable
    data_completeness:  float = 1.0      # 0-1, fraction of pollutants with live data
    satellite_fires:    int = 0
    fire_brightness:    float = 0.0


# -- CPCB / OpenAQ Data Fetchers -----------------------------------------------

class CPCBDataFetcher:
    """
    Fetches data from CPCB CAAQMS.
    Note: CPCB requires registration for API access.
    Register at: https://app.cpcbccr.com/ccr/#/caaqm-dashboard-all/caaqm-landing

    For the college project, use OpenAQ as a freely accessible alternative
    that mirrors CPCB station data.
    """
    BASE_URL = "https://app.cpcbccr.com/caaqms/api"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "MAICRAS-India-Research/1.0",
            "Accept":     "application/json",
        })

    def fetch_station_data(self, station_id: str) -> Optional[dict]:
        """Fetch latest readings for a CPCB station."""
        if not self.api_key:
            logger.warning("No CPCB API key - using OpenAQ fallback")
            return None
        try:
            url    = f"{self.BASE_URL}/getStationData"
            params = {"stationId": station_id, "criteria": "1Hours"}
            resp   = self.session.get(url, params=params, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"CPCB fetch error for {station_id}: {e}")
            return None


class OpenAQFetcher:
    """
    Free alternative: OpenAQ mirrors CPCB station data.
    No API key required for basic usage.
    Docs: https://docs.openaq.io/
    """
    BASE_URL = "https://api.openaq.io/v3"

    def __init__(self, api_key: Optional[str] = None):
        self.session = requests.Session()
        headers = {"Accept": "application/json"}
        if api_key:
            headers["X-API-Key"] = api_key
        self.session.headers.update(headers)

    def fetch_latest_by_city(self, city_name: str,
                              country: str = "IN") -> Optional[dict]:
        """Fetch latest sensor readings for a city."""
        try:
            url    = f"{self.BASE_URL}/locations"
            params = {"city": city_name, "country_id": country,
                      "limit": 5, "order_by": "lastUpdated"}
            resp   = self.session.get(url, params=params, timeout=12)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"OpenAQ fetch error for {city_name}: {e}")
            return None

    def parse_readings(self, city: str, raw_data: dict) -> Optional[PollutantReading]:
        """Parse OpenAQ response into PollutantReading."""
        results = raw_data.get("results", [])
        if not results:
            return None

        readings_map: dict[str, float] = {}
        for location in results:
            for sensor in location.get("sensors", []):
                param = sensor.get("parameter", {}).get("name", "").lower()
                value = sensor.get("latest", {}).get("value")
                if value is not None and param in ("pm25", "pm10", "no2", "so2", "o3", "co"):
                    readings_map[param] = float(value)

        if not readings_map:
            return None

        return PollutantReading(
            city        = city,
            timestamp   = timestamp_now(),
            pm25        = readings_map.get("pm25"),
            pm10        = readings_map.get("pm10"),
            no2         = readings_map.get("no2"),
            so2         = readings_map.get("so2"),
            o3          = readings_map.get("o3"),
            co          = readings_map.get("co"),
            nh3         = readings_map.get("nh3"),
            pb          = readings_map.get("pb"),
            source      = "openaq_cpcb",
            data_quality= "good",
        )


class WAQIFetcher:
    """
    WAQI - World Air Quality Index API.
    -----------------------------------------------------------------
    WHY USE THIS:
      * Free token, delivered instantly to your email
      * No registration approval needed (unlike CPCB)
      * Covers all 20 project cities with real CPCB-sourced data
      * 1,000 API calls/day on free tier - plenty for this project
      * Returns AQI + PM2.5, PM10, NO2, SO2, O3, CO in one call

    GET YOUR TOKEN (1 minute):
      1. Go to https://aqicn.org/data-platform/token/
      2. Enter your email and click "Send my token"
      3. Copy token from your email -> paste into .env as WAQI_TOKEN
    """
    BASE_URL = "https://api.waqi.info/feed"

    # WAQI city slug mapping - some cities need exact slugs
    CITY_SLUGS = {
        "Byrnihat":         "byrnihat",
        "Delhi":            "delhi",
        "Faridabad":        "faridabad",
        "Loni":             "loni",
        "Gurugram":         "gurgaon",
        "Noida":            "noida",
        "Greater Noida":    "greater-noida",
        "Ghaziabad":        "ghaziabad",
        "Muzaffarnagar":    "muzaffarnagar",
        "Bhiwadi":          "bhiwadi",
        "Sri Ganganagar":   "sri-ganganagar",
        "Hanumangarh":      "hanumangarh",
        "Mullanpur":        "mullanpur",
        "Patna":            "patna",
        "Mandi Gobindgarh": "mandi-gobindgarh",
        "Muzaffarpur":      "muzaffarpur",
        "Ballabgarh":       "ballabgarh",
        "Agra":             "agra",
        "Kanpur":           "kanpur",
        "Sonipat":          "sonipat",
    }

    def __init__(self, token: str):
        self.token   = token
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def fetch(self, city: str) -> Optional[dict]:
        """Fetch live AQI data for a city from WAQI."""
        slug = self.CITY_SLUGS.get(city, city.lower().replace(" ", "-"))
        url  = f"{self.BASE_URL}/{slug}/?token={self.token}"
        try:
            resp = self.session.get(url, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") != "ok":
                logger.warning(f"  WAQI [{city}]: status={data.get('status')} - "
                               f"{data.get('data', 'unknown error')}")
                return None
            return data.get("data", {})
        except requests.RequestException as e:
            logger.error(f"  WAQI fetch error [{city}]: {e}")
            return None

    def parse(self, city: str, data: dict) -> Optional[PollutantReading]:
        """
        Parse WAQI response into PollutantReading.

        WAQI response structure:
          data.aqi          -> composite AQI
          data.iaqi.pm25.v  -> PM2.5 ug/m3
          data.iaqi.pm10.v  -> PM10 ug/m3
          data.iaqi.no2.v   -> NO2 ug/m3
          data.iaqi.so2.v   -> SO2 ug/m3
          data.iaqi.o3.v    -> O3 ug/m3
          data.iaqi.co.v    -> CO (ppm x10 units, convert to mg/m3)
          data.time.s       -> observation timestamp string
        """
        iaqi = data.get("iaqi", {})

        def get_val(param: str) -> Optional[float]:
            v = iaqi.get(param, {}).get("v")
            return float(v) if v is not None else None

        pm25   = get_val("pm25")
        pm10   = get_val("pm10")
        no2    = get_val("no2")
        so2    = get_val("so2")
        o3     = get_val("o3")
        co_raw = get_val("co")
        # WAQI CO is in ppm*10 units - convert to mg/m3
        co = round(co_raw / 8.73, 3) if co_raw is not None else None

        # Treat 0 as missing - WAQI sometimes returns 0 for unavailable sensors
        pm25 = pm25 if (pm25 and pm25 > 0) else None
        pm10 = pm10 if (pm10 and pm10 > 0) else None

        if pm25 is None and pm10 is None:
            logger.warning(f"  WAQI [{city}]: no valid PM readings")
            return None

        obs_time = data.get("time", {}).get("s", timestamp_now())

        return PollutantReading(
            city         = city,
            timestamp    = obs_time,
            pm25         = pm25,
            pm10         = pm10,
            no2          = no2,
            so2          = so2,
            o3           = o3,
            co           = co,
            nh3          = get_val("nh3"),
            source       = "waqi",
            data_quality = "good",
        )


class OpenWeatherFetcher:
    """
    OpenWeather Air Pollution API.
    Provides current, forecast, and historical data.
    """
    BASE_URL = "http://api.openweathermap.org/data/2.5/air_pollution"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session = requests.Session()

    def fetch_current(self, lat: float, lon: float) -> Optional[dict]:
        """Fetch latest air pollution for coordinates."""
        url = f"{self.BASE_URL}?lat={lat}&lon={lon}&appid={self.api_key}"
        try:
            resp = self.session.get(url, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"OpenWeather fetch error: {e}")
            return None

    def fetch_historical(self, lat: float, lon: float, 
                         start: int, end: int) -> Optional[dict]:
        """
        Fetch historical air pollution.
        start, end: Unix timestamps.
        """
        url = (f"{self.BASE_URL}/history?lat={lat}&lon={lon}"
               f"&start={start}&end={end}&appid={self.api_key}")
        try:
            resp = self.session.get(url, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"OpenWeather historical error: {e}")
            return None

    def parse(self, city: str, data: dict) -> Optional[PollutantReading]:
        """Parse OpenWeather response (list[0]) into PollutantReading."""
        list_data = data.get("list", [])
        if not list_data:
            return None
        
        main = list_data[0]
        comps = main.get("components", {})
        ts = main.get("dt", int(time.time()))
        
        return PollutantReading(
            city         = city,
            timestamp    = datetime.fromtimestamp(ts, timezone.utc).isoformat(),
            pm25         = comps.get("pm2_5"),
            pm10         = comps.get("pm10"),
            no2          = comps.get("no2"),
            so2          = comps.get("so2"),
            o3           = comps.get("o3"),
            co           = comps.get("co"),
            nh3          = comps.get("nh3"),
            pb           = comps.get("pb"),
            source       = "openweather",
            data_quality = "good",
        )


class OpenMeteoAQFetcher:
    """
    Open-Meteo Air Quality API (no API key required).
    Docs: https://open-meteo.com/en/docs/air-quality-api
    """
    BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def fetch_current(self, lat: float, lon: float) -> Optional[dict]:
        hourly = "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide,ammonia"
        try:
            resp = self.session.get(
                self.BASE_URL,
                params={"latitude": lat, "longitude": lon, "hourly": hourly, "timezone": "auto"},
                timeout=12,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"Open-Meteo AQ fetch error: {e}")
            return None

    def parse(self, city: str, data: dict) -> Optional[PollutantReading]:
        hourly = data.get("hourly", {})
        times = hourly.get("time", [])
        if not times:
            return None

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

        def val(key: str) -> Optional[float]:
            arr = hourly.get(key, [])
            if idx < len(arr) and arr[idx] is not None:
                return float(arr[idx])
            return None

        pm25 = val("pm2_5")
        pm10 = val("pm10")
        no2 = val("nitrogen_dioxide")
        so2 = val("sulphur_dioxide")
        o3 = val("ozone")
        co_ugm3 = val("carbon_monoxide")
        nh3 = val("ammonia")

        # Convert CO from ug/m3 to mg/m3
        co = round(co_ugm3 / 1000.0, 3) if co_ugm3 is not None else None
        if pm25 is None and pm10 is None:
            return None

        return PollutantReading(
            city=city,
            timestamp=times[idx],
            pm25=pm25,
            pm10=pm10,
            no2=no2,
            so2=so2,
            o3=o3,
            co=co,
            nh3=nh3,
            source="open_meteo_air_quality",
            data_quality="good",
        )


class SimulatedFetcher:
    """
    Generates realistic simulated data for development/testing.
    Uses historically observed ranges for each city.
    Replace with real API calls in production.
    """

    # Typical winter (Oct-Feb) PM2.5 ranges per city [min, max, mean]
    PM25_WINTER_RANGE = {
        "Byrnihat":        [90,  180, 128],
        "Delhi":           [70,  250,  92],
        "Faridabad":       [60,  200,  83],
        "Loni":            [55,  160,  80],
        "Gurugram":        [50,  180,  76],
        "Noida":           [55,  160,  74],
        "Greater Noida":   [50,  150,  72],
        "Ghaziabad":       [50,  150,  70],
        "Muzaffarnagar":   [45,  140,  68],
        "Bhiwadi":         [45,  130,  66],
        "Sri Ganganagar":  [40,  120,  64],
        "Hanumangarh":     [38,  115,  62],
        "Mullanpur":       [35,  110,  60],
        "Patna":           [40,  120,  58],
        "Mandi Gobindgarh":[35,  110,  56],
        "Muzaffarpur":     [35,  105,  54],
        "Ballabgarh":      [35,  100,  52],
        "Agra":            [30,  100,  50],
        "Kanpur":          [30,   95,  48],
        "Sonipat":         [28,   95,  46],
    }

    def get_reading(self, city: str) -> PollutantReading:
        """Generate a realistic simulated reading."""
        rng = self.PM25_WINTER_RANGE.get(city, [30, 100, 60])
        pm25 = round(random.gauss(rng[2], (rng[1] - rng[0]) / 4), 1)
        pm25 = max(rng[0] * 0.5, min(rng[1] * 1.2, pm25))

        # Co-pollutants correlated with PM2.5
        pm10  = round(pm25 * random.uniform(1.4, 1.8), 1)
        no2   = round(pm25 * random.uniform(0.3, 0.6), 1)
        so2   = round(pm25 * random.uniform(0.1, 0.3), 1)
        o3    = round(max(10, 80 - pm25 * 0.2 + random.gauss(0, 5)), 1)
        co    = round(pm25 * random.uniform(0.05, 0.15), 2)

        # NH3 correlates with agricultural burning; Pb with industrial clusters
        crop_burn = city in {
            "Mullanpur", "Mandi Gobindgarh", "Sri Ganganagar",
            "Hanumangarh", "Muzaffarnagar", "Sonipat", "Ballabgarh",
        }
        industrial = city in {
            "Kanpur", "Ghaziabad", "Faridabad", "Bhiwadi",
            "Mandi Gobindgarh", "Loni",
        }
        nh3 = round(pm25 * random.uniform(0.8, 1.4), 1) if crop_burn else round(pm25 * random.uniform(0.3, 0.6), 1)
        pb  = round(pm25 * random.uniform(0.003, 0.008), 4) if industrial else round(pm25 * random.uniform(0.001, 0.003), 4)

        return PollutantReading(
            city        = city,
            timestamp   = timestamp_now(),
            pm25=pm25, pm10=pm10, no2=no2,
            so2=so2,   o3=o3,    co=co,
            nh3=nh3,   pb=pb,
            source      = "simulated",
            data_quality= "estimated",
        )


# -- Source Attribution --------------------------------------------------------

def get_seasonal_source(city: str) -> str:
    """
    Returns dominant pollution source based on current season.
    Oct-Feb: crop burning dominant in Punjab/Haryana/UP cities
    Mar-May: dust & heat dominant in Rajasthan cities
    Jun-Sep: industrial sources more prominent (monsoon clears much)
    """
    month = datetime.now(timezone.utc).month

    crop_burn_cities = {
        "Mullanpur", "Mandi Gobindgarh", "Sri Ganganagar",
        "Hanumangarh", "Muzaffarnagar", "Sonipat", "Ballabgarh",
    }
    city_meta = CITIES.get(city, {})
    base_source = city_meta.get("primary_air_source", "mixed")

    if city in crop_burn_cities and month in (10, 11):
        return "crop_stubble_burning"
    if city in ("Sri Ganganagar", "Hanumangarh") and month in (3, 4, 5):
        return "desert_dust_summer"
    if month in (6, 7, 8, 9):
        return f"{base_source}_monsoon_reduced"
    return base_source


# -- Alert Engine --------------------------------------------------------------

ALERT_THRESHOLDS = {
    "aqi":  [
        (300, "warning",   "AQI Very Poor",  "Avoid outdoor activity, issue public advisory"),
        (400, "critical",  "AQI Severe",     "Close schools, halt construction, activate GRAP"),
        (450, "emergency", "AQI Emergency",  "Health emergency - restrict all outdoor activity"),
    ],
    "pm25": [
        (90,  "warning",   "PM2.5 elevated", "Issue health advisory for sensitive groups"),
        (150, "critical",  "PM2.5 critical", "Recommend N95 masks, restrict outdoor events"),
        (250, "emergency", "PM2.5 hazardous","Trigger emergency GRAP Stage IV measures"),
    ],
    "no2":  [
        (80,  "warning",   "NO2 elevated",   "Monitor traffic hotspots"),
        (150, "critical",  "NO2 critical",   "Investigate industrial sources"),
    ],
}


def check_alerts(city: str, readings: PollutantReading,
                 aqi_result: dict) -> list[AlertEvent]:
    """Generate alerts if any pollutant or AQI crosses thresholds."""
    alerts: list[AlertEvent] = []
    ts = timestamp_now()

    # AQI-level alerts
    aqi_val = aqi_result.get("aqi") or 0
    for threshold, severity, alert_type, action in ALERT_THRESHOLDS["aqi"]:
        if aqi_val >= threshold:
            alerts.append(AlertEvent(
                city=city, timestamp=ts,
                alert_type=alert_type, severity=severity,
                value=aqi_val, threshold=threshold,
                message=f"{city} AQI at {aqi_val} ({aqi_result['category']})",
                recommended_action=action,
            ))
            break   # Only trigger highest applicable level

    # PM2.5-specific alerts
    pm25 = readings.pm25 or 0
    for threshold, severity, alert_type, action in ALERT_THRESHOLDS["pm25"]:
        if pm25 >= threshold:
            alerts.append(AlertEvent(
                city=city, timestamp=ts,
                alert_type=f"pm25_{alert_type.lower().replace(' ', '_')}",
                severity=severity,
                value=pm25, threshold=threshold,
                message=f"{city} PM2.5 = {pm25} ug/m3 ({round(pm25/5, 1)}x WHO limit)",
                recommended_action=action,
            ))
            break

    return alerts


# -- Health Impact Estimation --------------------------------------------------

def estimate_health_impact(city: str, pm25: float) -> HealthImpact:
    """
    Estimate annual health burden using WHO concentration-response functions.

    Based on:
    - Global Burden of Disease 2019 PM2.5 mortality coefficients
    - IHME India state-level baseline mortality rates
    - Population from CITIES config

    Formula: excess_mortality = population x baseline_rate x (1 - exp(-beta x max(0, PM2.5 - 5)))
    beta = 0.0002 (WHO GBD 2019 coefficient for all-cause mortality per ug/m3)
    """
    city_meta   = CITIES.get(city, {})
    population  = city_meta.get("population", 500000)
    baseline_mr = 7.2 / 1000   # India all-cause mortality rate per person per year

    beta                      = 0.0002
    excess_fraction           = 1 - math.exp(-beta * max(0, pm25 - 5))
    excess_mortality_annual   = round(population * baseline_mr * excess_fraction)

    # DALY estimate: ~10 DALYs lost per excess death (WHO India estimate)
    daly_lost_annual = round(excess_mortality_annual * 10)

    # Children at risk (assume 28% of Indian city population is < 15)
    children_at_risk = int(population * 0.28 * min(1.0, pm25 / 100))

    # % with likely respiratory symptoms (empirical from NCAP studies)
    resp_burden = round(min(60, (pm25 / 500) * 100 * 1.5), 1)

    return HealthImpact(
        city                    = city,
        population              = population,
        pm25_concentration      = pm25,
        excess_mortality_annual = excess_mortality_annual,
        daly_lost_annual        = daly_lost_annual,
        children_at_risk        = children_at_risk,
        respiratory_burden_pct  = resp_burden,
    )


# -- Main Agent Class ----------------------------------------------------------

class AQIMonitorAgent:
    """
    Main AQI Monitor Agent.

    Usage:
        agent = AQIMonitorAgent(openaq_api_key="your_key")
        report = agent.run_city("Delhi")
        all_reports = agent.run_all_cities()
    """

    def __init__(self,
                 cpcb_api_key:   Optional[str] = None,
                 openaq_api_key: Optional[str] = None,
                 waqi_token:     Optional[str] = None,
                 owm_api_key:    Optional[str] = None,
                 use_simulation: bool = True):
        """
        Fetch priority: Open-Meteo -> WAQI -> OpenWeather -> CPCB -> KB fallback.

        Args:
            cpcb_api_key:   CPCB CAAQMS key  - apply at cpcbccr.com (3-7 days)
            openaq_api_key: OpenAQ key        - instant at explore.openaq.io
            waqi_token:     WAQI token        - instant at aqicn.org/data-platform/token
            owm_api_key:    OpenWeather API key - instant at openweathermap.org
            use_simulation: fallback to simulation when all APIs unavailable
        """
        self.cpcb_fetcher   = CPCBDataFetcher(cpcb_api_key) if cpcb_api_key else None
        self.openaq_fetcher = None
        self.waqi_fetcher   = WAQIFetcher(waqi_token) if waqi_token else None
        self.owm_fetcher    = OpenWeatherFetcher(owm_api_key) if owm_api_key else None
        self.meteoaq_fetcher = OpenMeteoAQFetcher()
        self.sim_fetcher    = SimulatedFetcher()
        self.kb             = KnowledgeEngine()
        self.use_simulation = use_simulation
        logger.info("AQIMonitorAgent initialised - "
                    f"CPCB={'yes' if cpcb_api_key else 'no'} | "
                    f"OpenAQ=disabled | "
                    f"WAQI={'yes' if waqi_token else 'no'} | "
                    f"OpenWeather={'yes' if owm_api_key else 'no'} | "
                    f"Simulation={use_simulation}")

    def _fetch_readings(self, city: str) -> PollutantReading:
        """
        Fetch with priority: Open-Meteo -> WAQI -> OpenWeather -> CPCB -> KB fallback.
        Automatically falls through to the next source on any failure.
        """
        city_meta  = CITIES[city]
        station_id = city_meta["cpcb_station_id"]

        # 1. Open-Meteo Air Quality (no token, current working primary)
        meteo_raw = self.meteoaq_fetcher.fetch_current(city_meta["lat"], city_meta["lon"])
        if meteo_raw:
            parsed = self.meteoaq_fetcher.parse(city, meteo_raw)
            if parsed:
                logger.info(f"  [{city}] source=OpenMeteoAQ")
                return parsed

        # 2. WAQI - instant free token from aqicn.org
        if self.waqi_fetcher:
            waqi_data = self.waqi_fetcher.fetch(city)
            if waqi_data:
                parsed = self.waqi_fetcher.parse(city, waqi_data)
                if parsed:
                    logger.info(f"  [{city}] source=WAQI  "
                                f"PM2.5={parsed.pm25} PM10={parsed.pm10} "
                                f"NO2={parsed.no2}")
                    return parsed

        # 3. OpenWeather - global data based on coordinates
        if self.owm_fetcher:
            owm_raw = self.owm_fetcher.fetch_current(city_meta["lat"], city_meta["lon"])
            if owm_raw:
                parsed = self.owm_fetcher.parse(city, owm_raw)
                if parsed:
                    logger.info(f"  [{city}] source=OpenWeather")
                    return parsed

        # 4. CPCB CAAQMS - official Indian government data (needs API key)
        if self.cpcb_fetcher:
            cpcb_raw = self.cpcb_fetcher.fetch_station_data(station_id)
            if cpcb_raw:
                logger.info(f"  [{city}] source=CPCB")
                return self._parse_cpcb(city, cpcb_raw)

        # 5. Knowledge-base grounded fallback (historical telemetry extracted to SQLite)
        kb_grounded = self._ground_from_kb(city)
        if kb_grounded:
            logger.info(f"  [{city}] source=knowledge_base_grounded")
            return kb_grounded

        # 6. Simulation - realistic data based on historical ranges
        if self.use_simulation:
            logger.warning(f"  [{city}] source=simulation (no live API available)")
            return self.sim_fetcher.get_reading(city)

        # No data at all
        return PollutantReading(city=city, timestamp=timestamp_now(),
                                source="none", data_quality="missing")

    def _ground_from_kb(self, city: str) -> Optional[PollutantReading]:
        """Build best-effort city reading from historical knowledge-base telemetry."""
        params = ["pm25", "pm10", "no2", "so2", "o3", "co", "nh3", "pb"]
        values = {}
        total_samples = 0
        for p in params:
            hist = self.kb.get_city_air_history(city, p)
            if hist.get("samples", 0) > 0 and hist.get("avg", 0) > 0:
                values[p] = float(hist["avg"])
                total_samples += int(hist["samples"])

        if "pm25" not in values and "pm10" not in values:
            return None

        month = datetime.now(timezone.utc).month
        season_factor = 1.0
        if month in (7, 8, 9):
            season_factor = 0.82
        elif month in (11, 12, 1, 2):
            season_factor = 1.18

        for p in ("pm25", "pm10", "no2", "so2", "co", "nh3", "pb"):
            if p in values:
                values[p] = round(values[p] * season_factor, 3)
        if "o3" in values:
            inv = 1.0 / season_factor if season_factor != 0 else 1.0
            values["o3"] = round(values["o3"] * max(0.75, min(1.25, inv)), 3)

        return PollutantReading(
            city=city,
            timestamp=timestamp_now(),
            pm25=values.get("pm25"),
            pm10=values.get("pm10"),
            no2=values.get("no2"),
            so2=values.get("so2"),
            o3=values.get("o3"),
            co=values.get("co"),
            nh3=values.get("nh3"),
            pb=values.get("pb"),
            source="knowledge_base_grounded",
            data_quality="estimated",
        )

    def _parse_cpcb(self, city: str, raw: dict) -> PollutantReading:
        """Parse CPCB API response. Adjust keys if CPCB changes their schema."""
        data = raw.get("data", {}).get("stationData", {})
        return PollutantReading(
            city        = city,
            timestamp   = data.get("toDate", timestamp_now()),
            pm25        = data.get("PM2.5"),
            pm10        = data.get("PM10"),
            no2         = data.get("NO2"),
            so2         = data.get("SO2"),
            o3          = data.get("Ozone"),
            co          = data.get("CO"),
            nh3         = data.get("NH3"),
            pb          = data.get("Pb"),
            source      = "cpcb_caaqms",
            data_quality= "good",
        )

    def run_historical(self, city: str, days: int = 1) -> list[CityAirReport]:
        """Fetch historical reports for a city for the last N days."""
        if not self.owm_fetcher:
            logger.warning("Historical fetch requires OpenWeather API key")
            return []

        city_meta = CITIES[city]
        end_ts = int(time.time())
        start_ts = end_ts - (days * 24 * 3600)
        
        raw_data = self.owm_fetcher.fetch_historical(
            city_meta["lat"], city_meta["lon"], start_ts, end_ts
        )
        
        if not raw_data or "list" not in raw_data:
            return []
            
        reports = []
        # Sample every 6 hours to avoid bloating
        for entry in raw_data["list"][::6]:
            reading = self.owm_fetcher.parse(city, {"list": [entry]})
            if reading:
                # Calculate AQI for this historical reading
                pollutant_dict = {
                    k: v for k, v in {
                        "pm25": reading.pm25, "pm10": reading.pm10,
                        "no2":  reading.no2,  "so2":  reading.so2,
                        "o3":   reading.o3,   "co":   reading.co,
                    }.items() if v is not None
                }
                aqi_res = calculate_aqi(pollutant_dict)
                
                reports.append(CityAirReport(
                    city=city, state=city_meta["state"],
                    timestamp=reading.timestamp, readings=reading,
                    aqi=aqi_res.get("aqi") or 0,
                    aqi_category=aqi_res.get("category", "Unknown"),
                    dominant_pollutant=aqi_res.get("dominant_pollutant", "pm25"),
                    sub_indices=aqi_res.get("sub_indices", {}),
                    primary_source=city_meta["primary_air_source"],
                    seasonal_source=get_seasonal_source(city),
                    data_completeness=len(pollutant_dict)/6.0
                ))
        return reports

    def run_city(self, city: str) -> CityAirReport:
        """
        Run the full AQI monitoring pipeline for a single city.
        Returns a complete CityAirReport.
        """
        if city not in CITIES:
            raise ValueError(f"City '{city}' not in CITIES config. "
                             f"Available: {list(CITIES.keys())}")

        city_meta = CITIES[city]
        logger.info(f"Running AQI Monitor for {city} ({city_meta['state']})")

        # 1. Fetch sensor data
        readings = self._fetch_readings(city)

        # 2. Compute AQI including NH3 and Pb (CPCB NAAQS)
        pollutant_dict = {
            k: v for k, v in {
                "pm25": readings.pm25, "pm10": readings.pm10,
                "no2":  readings.no2,  "so2":  readings.so2,
                "o3":   readings.o3,   "co":   readings.co,
                "nh3":  readings.nh3,  "pb":   readings.pb,
            }.items() if v is not None
        }
        aqi_result = calculate_aqi(pollutant_dict)

        # 3. Data completeness (8 parameters now tracked)
        completeness = len(pollutant_dict) / 8.0

        # 4. Alerts
        alerts = check_alerts(city, readings, aqi_result)
        if alerts:
            for a in alerts:
                logger.warning(f"  ALERT [{a.severity.upper()}] {a.message}")

        # 5. Health impact
        health = None
        if readings.pm25 is not None:
            health = estimate_health_impact(city, readings.pm25)

        # 6. Seasonal source
        seasonal_src = get_seasonal_source(city)

        # 7. Trend analysis (24h)
        trend = "stable"
        if self.owm_fetcher:
            try:
                hist = self.run_historical(city, days=1)
                if hist:
                    avg_past_aqi = sum(r.aqi for r in hist) / len(hist)
                    current_aqi = aqi_result.get("aqi") or 0
                    diff = current_aqi - avg_past_aqi
                    if diff > 10:  trend = "worsening"
                    elif diff < -10: trend = "improving"
            except Exception as e:
                logger.error(f"Trend analysis failed for {city}: {e}")

        # 8. Satellite Evidence (New Milestone 2 Feature)
        satellite_data = SatelliteFetcher().get_fire_clusters(city_meta["lat"], city_meta["lon"])
        if satellite_data.get("fire_count", 0) > 0:
            logger.warning(f"  SATELLITE EVIDENCE: {satellite_data['fire_count']} active fires detected near {city}")

        report = CityAirReport(
            city               = city,
            state              = city_meta["state"],
            timestamp          = readings.timestamp,
            readings           = readings,
            aqi                = aqi_result.get("aqi") or 0,
            aqi_category       = aqi_result.get("category", "Unknown"),
            dominant_pollutant = aqi_result.get("dominant_pollutant", "pm25"),
            sub_indices        = aqi_result.get("sub_indices", {}),
            primary_source     = city_meta["primary_air_source"],
            seasonal_source    = seasonal_src,
            alerts             = alerts,
            health_impact      = health,
            trend_24h          = trend,
            data_completeness  = round(completeness, 2),
            satellite_fires    = satellite_data.get("fire_count", 0),
            fire_brightness    = satellite_data.get("max_brightness", 0.0)
        )

        logger.info(f"  [{city}] AQI={report.aqi} ({report.aqi_category}) "
                    f"PM2.5={readings.pm25} Alerts={len(alerts)}")
        return report

    def run_all_cities(self, delay_seconds: float = 0.5) -> list[CityAirReport]:
        """
        Run AQI monitoring for all 20 cities.
        delay_seconds: pause between API calls to avoid rate limiting.
        """
        logger.info(f"Starting AQI scan for all {len(CITIES)} cities...")
        reports = []
        for i, city in enumerate(CITIES.keys(), 1):
            logger.info(f"[{i}/{len(CITIES)}] Processing {city}")
            try:
                report = self.run_city(city)
                reports.append(report)
            except Exception as e:
                logger.error(f"Failed to process {city}: {e}")
            if delay_seconds > 0:
                time.sleep(delay_seconds)

        # Summary stats
        aqi_values = [r.aqi for r in reports if r.aqi]
        if aqi_values:
            logger.info(f"\nScan complete - {len(reports)} cities processed")
            logger.info(f"  AQI range  : {min(aqi_values)} - {max(aqi_values)}")
            logger.info(f"  Mean AQI   : {round(sum(aqi_values)/len(aqi_values), 1)}")
            severe = [r.city for r in reports if r.aqi >= 400]
            if severe:
                logger.warning(f"  SEVERE AQI : {', '.join(severe)}")

        return reports

    def get_ranked_cities(self, reports: list[CityAirReport]) -> list[dict]:
        """Return cities ranked by AQI, worst first."""
        ranked = sorted(reports, key=lambda r: r.aqi, reverse=True)
        return [
            {
                "rank":              i + 1,
                "city":              r.city,
                "state":             r.state,
                "aqi":               r.aqi,
                "category":          r.aqi_category,
                "pm25":              r.readings.pm25,
                "dominant_source":   r.seasonal_source,
                "alerts":            len(r.alerts),
                "excess_deaths_yr":  r.health_impact.excess_mortality_annual
                                     if r.health_impact else "N/A",
            }
            for i, r in enumerate(ranked)
        ]


# -- Quick demo run ------------------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*65)
    print("  MAICRAS-India  |  AQI Monitor Agent  |  Demo Run")
    print("="*65 + "\n")

    # Initialise with simulation mode (no API keys needed for testing)
    agent = AQIMonitorAgent(use_simulation=True)

    # Run all 20 cities
    all_reports = agent.run_all_cities(delay_seconds=0)

    # Print ranked table
    print("\n-- City Rankings by AQI (worst first) ----------------------")
    print(f"{'#':<4} {'City':<20} {'State':<15} {'AQI':<6} "
          f"{'Category':<14} {'PM2.5':>7} {'Alerts':>7}")
    print("-" * 78)

    for row in agent.get_ranked_cities(all_reports):
        print(f"{row['rank']:<4} {row['city']:<20} {row['state']:<15} "
              f"{row['aqi']:<6} {row['category']:<14} "
              f"{str(row['pm25'])+'ug':>7} {row['alerts']:>7}")

    # Show health impact for top 3
    print("\n-- Health Impact - Top 3 Cities ----------------------------")
    for report in sorted(all_reports, key=lambda r: r.aqi, reverse=True)[:3]:
        h = report.health_impact
        if h:
            print(f"\n  {report.city} (AQI {report.aqi})")
            print(f"    PM2.5            : {h.pm25_concentration} ug/m3 "
                  f"({round(h.pm25_concentration/5, 1)}x WHO limit)")
            print(f"    Excess deaths/yr : ~{h.excess_mortality_annual:,}")
            print(f"    DALY lost/yr     : ~{h.daly_lost_annual:,}")
            print(f"    Children at risk : ~{h.children_at_risk:,}")

    # Show any active alerts
    all_alerts = [a for r in all_reports for a in r.alerts]
    if all_alerts:
        print(f"\n-- Active Alerts ({len(all_alerts)} total) --------------------------")
        for a in sorted(all_alerts, key=lambda x: x.severity, reverse=True)[:5]:
            print(f"  [{a.severity.upper()}] {a.city}: {a.message}")
            print(f"    Action: {a.recommended_action}")
