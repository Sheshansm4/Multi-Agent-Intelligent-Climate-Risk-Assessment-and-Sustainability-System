# -----------------------------------------------------------------------------
# MAICRAS-India  |  agents/river_quality_agent.py
#
# River Quality Agent
# -------------------
# Responsibilities:
#   1. Fetch river water quality data from CPCB WQM + NMCG APIs
#   2. Calculate Water Quality Index (WQI) per city river stretch
#   3. Detect critical threshold breaches (DO crash, BOD spike, toxic metals)
#   4. Estimate GHG emissions (CH4, N2O) from polluted water bodies
#      - this is the bridge connecting water pollution to climate change
#   5. Identify groundwater contamination risk (arsenic, fluoride, chromium)
#   6. Return CityWaterReport for the Orchestrator
#
# Data sources:
#   Primary  : CPCB WQM   - https://cpcb.nic.in/wqm/
#   Secondary: NMCG       - https://nmcg.nic.in (Ganga basin)
#   Tertiary : CGWB       - https://cgwb.gov.in (groundwater)
#   Satellite: ISRO MOSDAC - https://mosdac.gov.in (turbidity/chlorophyll)
# -----------------------------------------------------------------------------

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Optional

import requests

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config.cities import CITIES, WATER_LIMITS
from utils.helpers  import calculate_wqi, get_logger, timestamp_now
from knowledge_base.kb_engine import KnowledgeEngine

logger = get_logger("RiverQualityAgent")


# -- Data models ---------------------------------------------------------------

@dataclass
class WaterReading:
    """Raw water quality measurements for a single river stretch / city."""
    city:             str
    river:            str
    station_id:       str
    timestamp:        str
    # Core parameters
    do:               Optional[float] = None   # Dissolved Oxygen   mg/L (>5 safe)
    bod:              Optional[float] = None   # Biochemical O2 Demand mg/L (<3 safe)
    cod:              Optional[float] = None   # Chemical O2 Demand  mg/L
    ph:               Optional[float] = None   # pH (6.5-8.5 safe)
    tds:              Optional[float] = None   # Total Dissolved Solids mg/L
    turbidity:        Optional[float] = None   # NTU
    nitrate:          Optional[float] = None   # mg/L (<45 safe)
    fecal_coliforms:  Optional[float] = None   # MPN/100mL (<500 safe)
    # Toxic metals (mg/L)
    chromium:         Optional[float] = None   # (<0.05 safe)
    arsenic:          Optional[float] = None   # (<0.01 safe)
    fluoride:         Optional[float] = None   # (<1.5 safe)
    lead:             Optional[float] = None   # (<0.01 safe)
    # Advanced Indian climate factors (BIS IS 2296 & WHO Guidelines)
    total_nitrogen:   Optional[float] = None   # TKN mg/L (<10 safe) — agricultural runoff
    cadmium:          Optional[float] = None   # mg/L (<0.003 safe) — industrial effluent
    source:           str = "cpcb_wqm"
    data_quality:     str = "good"


@dataclass
class GHGFromWater:
    """
    Estimated greenhouse gas emissions from polluted water bodies.
    Polluted rivers/lakes with high BOD emit CH4 and N2O -
    directly contributing to climate change.
    """
    city:           str
    river:          str
    # Methane from anaerobic decomposition of organic waste
    ch4_emission_kg_per_day:  float   # kg CH4/day from river stretch
    ch4_co2_equivalent:       float   # tonnes CO2e/year
    # Nitrous oxide from nitrification/denitrification in water
    n2o_emission_kg_per_day:  float   # kg N2O/day
    n2o_co2_equivalent:       float   # tonnes CO2e/year
    # Total
    total_co2e_annual:        float   # tonnes CO2e/year
    calculation_basis:        str


@dataclass
class GroundwaterRisk:
    """Groundwater contamination status for a city."""
    city:              str
    arsenic_risk:      str    # safe | elevated | critical
    fluoride_risk:     str
    nitrate_risk:      str
    depth_to_water_m:  Optional[float]
    trend:             str    # falling | stable | rising
    affected_pop_est:  int


@dataclass
class WaterAlert:
    """Alert triggered when water quality parameter crosses threshold."""
    city:           str
    river:          str
    timestamp:      str
    parameter:      str
    severity:       str      # warning | critical | emergency
    observed_value: float
    safe_limit:     float
    message:        str
    action:         str


@dataclass
class CityWaterReport:
    """Complete water quality report for one city - output to Orchestrator."""
    city:               str
    state:              str
    river:              str
    river_basin:        str
    timestamp:          str
    readings:           WaterReading
    wqi:                float
    wqi_category:       str
    sub_scores:         dict
    primary_pollutant:  str
    pollution_source:   str
    ghg_emissions:      Optional[GHGFromWater] = None
    groundwater:        Optional[GroundwaterRisk] = None
    treatment_gap:      Optional[dict] = None
    alerts:             list[WaterAlert] = field(default_factory=list)
    cpcb_priority:      str = "Unknown"       # Priority I / II / III
    namami_gange:       bool = False          # Is this city on Namami Gange list?
    data_completeness:  float = 1.0


# -- Simulated Water Data -------------------------------------------------------

class SimulatedWaterFetcher:
    """
    Realistic simulated water quality data for testing.
    Values based on CPCB river stretch pollution reports 2022-24.
    Replace with real CPCB WQM API calls in production.
    """

    # Typical observed values: [DO, BOD, COD, pH, TDS, FC, Chromium, Arsenic, Fluoride, TotalN, Cadmium]
    RIVER_PROFILES = {
        # City: [DO, BOD, COD, pH, TDS, FC(MPN/100mL), Cr,    As,     Fluoride, TN,    Cd]
        "Delhi":            [0.5,  32,  85,  7.8, 890,  2_000_000, 0.040, 0.0020, 0.8, 18.5, 0.0080],
        "Faridabad":        [1.2,  24,  68,  7.9, 750,    800_000, 0.060, 0.0030, 0.9, 15.2, 0.0060],
        "Ballabgarh":       [1.5,  20,  55,  7.7, 680,    600_000, 0.050, 0.0020, 0.7, 13.0, 0.0050],
        "Gurugram":         [2.0,  18,  48,  7.6, 620,    500_000, 0.040, 0.0020, 0.6, 11.5, 0.0040],
        "Noida":            [1.8,  22,  60,  7.8, 700,    700_000, 0.050, 0.0030, 0.7, 14.8, 0.0055],
        "Greater Noida":    [2.2,  20,  55,  7.7, 650,    600_000, 0.040, 0.0030, 0.6, 13.5, 0.0045],
        "Ghaziabad":        [1.5,  25,  70,  7.9, 760,    900_000, 0.070, 0.0040, 0.8, 16.0, 0.0065],
        "Loni":             [1.0,  30,  80,  8.0, 820,  1_200_000, 0.080, 0.0040, 0.9, 17.5, 0.0075],
        "Agra":             [2.5,  18,  50,  7.6, 600,    400_000, 0.040, 0.0020, 0.6, 11.0, 0.0035],
        "Kanpur":           [1.2,  22, 120,  7.5, 780,    900_000, 0.280, 0.0080, 1.1, 14.2, 0.0120],  # Tannery Cr
        "Sonipat":          [2.8,  15,  42,  7.5, 580,    350_000, 0.030, 0.0020, 0.5,  9.8, 0.0030],
        "Muzaffarnagar":    [1.8,  26,  95,  7.8, 840,    700_000, 0.020, 0.0030, 0.8, 16.5, 0.0040],  # Sugar mills
        "Patna":            [3.2,  12,  35,  7.4, 480,    300_000, 0.010, 0.0480, 0.6,  8.5, 0.0020],  # Arsenic belt
        "Muzaffarpur":      [3.8,  10,  28,  7.3, 420,    200_000, 0.010, 0.0320, 0.5,  7.2, 0.0015],  # Arsenic belt
        "Sri Ganganagar":   [4.5,   6,  18,  7.6, 680,     50_000, 0.010, 0.0050, 2.2,  5.5, 0.0010],  # Fluoride zone
        "Hanumangarh":      [4.2,   8,  22,  7.5, 720,     80_000, 0.010, 0.0040, 2.4,  6.2, 0.0012],  # Fluoride zone
        "Bhiwadi":          [3.0,  14,  40,  7.7, 860,    200_000, 0.120, 0.0060, 1.8, 10.5, 0.0090],  # Industrial
        "Mullanpur":        [4.0,   8,  24,  7.4, 380,    120_000, 0.020, 0.0030, 0.4,  6.8, 0.0015],
        "Mandi Gobindgarh": [3.5,  10,  30,  7.5, 420,    150_000, 0.060, 0.0030, 0.5,  8.0, 0.0070],  # Steel rolling
        "Byrnihat":         [3.8,  12,  38,  6.9, 510,    180_000, 0.080, 0.0040, 0.6,  9.5, 0.0050],  # Industrial
    }

    def get_reading(self, city: str) -> WaterReading:
        city_meta = CITIES[city]
        profile   = self.RIVER_PROFILES.get(city, [4.0, 5, 15, 7.5, 400, 50000, 0.02, 0.005, 0.8, 8.0, 0.002])
        noise     = lambda v, pct=0.12: max(0, v * (1 + random.uniform(-pct, pct)))

        return WaterReading(
            city            = city,
            river           = city_meta["river"],
            station_id      = city_meta["cpcb_water_station"],
            timestamp       = timestamp_now(),
            do              = round(noise(profile[0]), 2),
            bod             = round(noise(profile[1]), 2),
            cod             = round(noise(profile[2]), 1),
            ph              = round(noise(profile[3], 0.03), 2),
            tds             = round(noise(profile[4]), 0),
            fecal_coliforms = round(noise(profile[5])),
            chromium        = round(noise(profile[6]), 4),
            arsenic         = round(noise(profile[7]), 4),
            fluoride        = round(noise(profile[8]), 2),
            nitrate         = round(random.uniform(5, 35), 1),
            turbidity       = round(random.uniform(2, 40), 1),
            total_nitrogen  = round(noise(profile[9]), 2),
            cadmium         = round(noise(profile[10]), 5),
            source          = "simulated",
            data_quality    = "estimated",
        )


# -- CPCB WQM API Fetcher -------------------------------------------------------

class CPCBWaterFetcher:
    """
    Fetches data from CPCB Water Quality Monitoring network.
    Register for API access at: https://cpcb.nic.in/wqm/
    NMCG dashboard: https://nmcg.nic.in/NamamiGange.aspx
    """
    BASE_URL = "https://cpcb.nic.in/wqm/api"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def fetch_station(self, station_id: str) -> Optional[dict]:
        if not self.api_key:
            return None
        try:
            resp = self.session.get(
                f"{self.BASE_URL}/stationData",
                params={"stationId": station_id, "duration": "last24hr"},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"CPCB WQM fetch error {station_id}: {e}")
            return None


# -- GHG Estimation from Water Bodies -----------------------------------------

def estimate_water_ghg(city: str, readings: WaterReading) -> GHGFromWater:
    """
    Estimate CH4 and N2O emissions from polluted river stretch.

    Methodology:
    -------------
    CH4 from BOD decomposition (IPCC Tier 1, 2019 guidelines):
      Emission = BOD_load x Bo x MCF x 0.25 x (1 - oxidation_factor)
      Bo (max CH4 potential) = 0.6 kg CH4/kg BOD
      MCF (methane conversion factor) approx 0.3 for slow river
      River length estimated at 20 km stretch per city

    N2O from nitrogen cycling (IPCC 2019 wastewater):
      Emission = N_load x EF_N2O
      EF_N2O approx 0.005 kg N2O-N/kg N (rivers)

    These emissions contribute directly to India's GHG inventory and
    are factored into each city's climate risk score.
    """
    city_meta     = CITIES[city]
    population    = city_meta.get("population", 500000)
    river_name    = readings.river

    bod   = readings.bod or 5.0
    do    = readings.do  or 4.0
    fc    = readings.fecal_coliforms or 50000

    # Estimate BOD load: daily sewage volume x daily sewage volume x BOD concentration
    sewage_mld    = population * 0.135 / 1000   # 135 L/capita/day -> MLD
    bod_load_kgd  = sewage_mld * 1000 * bod * 0.001   # kg BOD/day

    # CH4 emission
    bo    = 0.6    # kg CH4/kg BOD maximum
    mcf   = 0.3 if do > 1 else 0.8   # Higher MCF if river is anoxic
    oxid  = 0.1    # oxidation factor
    ch4   = round(bod_load_kgd * bo * mcf * (1 - oxid), 2)

    # N2O emission (from nitrification/denitrification)
    n_load_kgd = sewage_mld * 1000 * 0.04 * 0.001   # ~40 mg/L TN in sewage
    ef_n2o     = 0.005
    n2o        = round(n_load_kgd * ef_n2o, 3)

    # Convert to CO2 equivalent/year (CH4 GWP=28, N2O GWP=265 over 100yr)
    ch4_co2e  = round(ch4  * 365 * 28  / 1000, 1)    # tonnes CO2e/yr
    n2o_co2e  = round(n2o  * 365 * 265 / 1000, 1)    # tonnes CO2e/yr
    total     = round(ch4_co2e + n2o_co2e, 1)

    return GHGFromWater(
        city                    = city,
        river                   = river_name,
        ch4_emission_kg_per_day = ch4,
        ch4_co2_equivalent      = ch4_co2e,
        n2o_emission_kg_per_day = n2o,
        n2o_co2_equivalent      = n2o_co2e,
        total_co2e_annual       = total,
        calculation_basis       = f"IPCC Tier1 | BOD={bod}mg/L | Pop={population:,}",
    )


# -- Groundwater Risk Assessment ------------------------------------------------

def assess_groundwater(city: str, readings: WaterReading) -> GroundwaterRisk:
    """Assess groundwater contamination risk from surface water readings."""
    city_meta  = CITIES[city]
    population = city_meta.get("population", 500000)

    def risk_level(val, safe, critical):
        if val is None:             return "unknown"
        if val <= safe:             return "safe"
        if val <= critical:         return "elevated"
        return "critical"

    arsenic_risk  = risk_level(readings.arsenic,  0.01, 0.05)
    fluoride_risk = risk_level(readings.fluoride, 1.5,  3.0)
    nitrate_risk  = risk_level(readings.nitrate,  45,   100)

    # Bihar cities have geological arsenic; Rajasthan has fluoride
    state = city_meta.get("state", "")
    if state == "Bihar" and readings.arsenic and readings.arsenic > 0.02:
        arsenic_risk = "critical"
    if state == "Rajasthan" and readings.fluoride and readings.fluoride > 1.5:
        fluoride_risk = "elevated"

    risk_count    = sum(1 for r in (arsenic_risk, fluoride_risk, nitrate_risk)
                        if r in ("elevated", "critical"))
    affected_pct  = min(0.40, risk_count * 0.12)
    affected_pop  = int(population * affected_pct)

    # Map groundwater depth from Central Ground Water Board (CGWB) standards
    state = city_meta.get("state", "")
    depth_to_water = 15.0  # National baseline average in meters
    if state in ["Punjab", "Haryana", "Delhi"]:
        depth_to_water = 45.0  # High depletion agricultural/urban zones
    elif state == "Rajasthan":
        depth_to_water = 60.0  # Extremely deep desert aquifer levels
    elif state in ["Bihar", "Assam"]:
        depth_to_water = 8.0   # Shallow alluvial water tables

    return GroundwaterRisk(
        city              = city,
        arsenic_risk      = arsenic_risk,
        fluoride_risk     = fluoride_risk,
        nitrate_risk      = nitrate_risk,
        depth_to_water_m  = depth_to_water,
        trend             = "falling" if state in ("Punjab", "Haryana", "Delhi", "Rajasthan") else "stable",
        affected_pop_est  = affected_pop,
    )


# -- Alert Engine ---------------------------------------------------------------

WATER_ALERT_RULES = [
    # (parameter, observed_fn, threshold, severity, message_tmpl, action)
    ("do",              lambda v: v < 2.0,  2.0,  "emergency",
     "DO critically low - aquatic life collapse imminent",
     "Emergency: Halt all industrial discharge, activate NMCG rapid response"),
    ("do",              lambda v: v < 4.0,  4.0,  "critical",
     "DO below safe limit - fish kill risk",
     "Restrict upstream discharge, increase aeration"),
    ("bod",             lambda v: v > 20,   20,   "critical",
     "BOD extremely high - severe organic pollution",
     "Identify and stop upstream sewage/industrial discharge"),
    ("bod",             lambda v: v > 6,    6,    "warning",
     "BOD above CPCB Class B limit",
     "Issue advisory, increase monitoring frequency"),
    ("fecal_coliforms", lambda v: v > 50000, 50000, "emergency",
     "Faecal coliforms 100x safe limit - no contact water",
     "Public health emergency - ban bathing/fishing, boil water advisory"),
    ("chromium",        lambda v: v > 0.1,  0.1,  "critical",
     "Chromium exceeds limit - toxic contamination",
     "Identify tannery/industrial source, regulatory action required"),
    ("arsenic",         lambda v: v > 0.01, 0.01, "critical",
     "Arsenic above WHO limit - drinking water risk",
     "Issue drinking water advisory, check treatment plants"),
    ("fluoride",        lambda v: v > 1.5,  1.5,  "warning",
     "Fluoride elevated - dental/skeletal fluorosis risk",
     "Monitor groundwater sources, consider defluoridation"),
]


def check_water_alerts(city: str, readings: WaterReading) -> list[WaterAlert]:
    """Generate alerts for breached water quality parameters."""
    alerts: list[WaterAlert] = []
    ts = timestamp_now()

    param_vals = {
        "do":             readings.do,
        "bod":            readings.bod,
        "fecal_coliforms":readings.fecal_coliforms,
        "chromium":       readings.chromium,
        "arsenic":        readings.arsenic,
        "fluoride":       readings.fluoride,
    }

    for param, condition, threshold, severity, msg_tmpl, action in WATER_ALERT_RULES:
        val = param_vals.get(param)
        if val is not None and condition(val):
            alerts.append(WaterAlert(
                city           = city,
                river          = readings.river,
                timestamp      = ts,
                parameter      = param,
                severity       = severity,
                observed_value = val,
                safe_limit     = threshold,
                message        = f"{city} ({readings.river}): {msg_tmpl}. "
                                 f"Observed: {val}, Limit: {threshold}",
                action         = action,
            ))

    return alerts


# -- CPCB Priority Classification ----------------------------------------------

CPCB_PRIORITY_MAP = {
    "Delhi":           "Priority I",
    "Faridabad":       "Priority I",
    "Ballabgarh":      "Priority I",
    "Loni":            "Priority I",
    "Ghaziabad":       "Priority I",
    "Noida":           "Priority I",
    "Greater Noida":   "Priority I",
    "Kanpur":          "Priority I",
    "Agra":            "Priority I",
    "Muzaffarnagar":   "Priority I",
    "Gurugram":        "Priority II",
    "Sonipat":         "Priority II",
    "Patna":           "Priority II",
    "Bhiwadi":         "Priority II",
    "Mullanpur":       "Priority II",
    "Mandi Gobindgarh":"Priority II",
    "Muzaffarpur":     "Priority II",
    "Sri Ganganagar":  "Priority III",
    "Hanumangarh":     "Priority III",
    "Byrnihat":        "Priority III",
}

NAMAMI_GANGE_CITIES = {"Delhi", "Kanpur", "Patna", "Agra", "Muzaffarnagar"}


def get_dominant_water_pollutant(readings: WaterReading) -> str:
    """Return the parameter causing the most concern."""
    scores = {}
    if readings.do  is not None: scores["do"]   = max(0, (5 - readings.do) / 5)
    if readings.bod is not None: scores["bod"]  = min(1, readings.bod / 30)
    if readings.fecal_coliforms is not None:
        scores["fecal_coliforms"] = min(1, readings.fecal_coliforms / 1_000_000)
    if readings.chromium is not None: scores["chromium"] = min(1, readings.chromium / 0.5)
    if readings.arsenic  is not None: scores["arsenic"]  = min(1, readings.arsenic / 0.05)
    return max(scores, key=scores.get) if scores else "mixed"


def compute_treatment_capacity_gap(city: str, readings: WaterReading) -> dict:
    """
    Compute exact capacity gap from grounded city baselines and adjust effective capacity
    using telemetry degradation signals (DO/BOD/fecal contamination).
    """
    meta = CITIES[city]
    sewage_mld = float(meta.get("sewage_mld", 0.0))
    installed_mld = float(meta.get("stp_capacity_mld", 0.0))
    planned_mld = float(meta.get("planned_stp_mld", 0.0))
    domestic_effluent_mld = float(meta.get("domestic_effluent_mld", sewage_mld * 0.78))
    industrial_effluent_mld = float(meta.get("industrial_effluent_mld", sewage_mld * 0.22))
    cetp_capacity_mld = float(meta.get("cetp_capacity_mld", industrial_effluent_mld * 0.65))

    if (domestic_effluent_mld + industrial_effluent_mld) <= 0 and sewage_mld <= 0:
        return {
            "sewage_mld": 0.0,
            "installed_stp_mld": installed_mld,
            "effective_stp_mld": installed_mld,
            "cetp_capacity_mld": cetp_capacity_mld,
            "effective_cetp_mld": cetp_capacity_mld,
            "domestic_effluent_mld": 0.0,
            "industrial_effluent_mld": 0.0,
            "domestic_gap_mld": 0.0,
            "industrial_gap_mld": 0.0,
            "combined_gap_mld": 0.0,
            "immediate_gap_mld": 0.0,
            "gap_after_planned_mld": 0.0,
            "utilization_factor": 1.0,
            "reference": meta.get("citation", "No citation"),
        }

    do_penalty = 0.0 if readings.do is None else max(0.0, (5.0 - readings.do) * 0.03)
    bod_penalty = 0.0 if readings.bod is None else max(0.0, (readings.bod - 3.0) * 0.015)
    fc_penalty = 0.0 if readings.fecal_coliforms is None else min(0.20, readings.fecal_coliforms / 1_000_000.0 * 0.08)
    utilization_factor = max(0.35, min(1.0, 1.0 - (do_penalty + bod_penalty + fc_penalty)))

    stp_effective_mld = round(installed_mld * utilization_factor, 2)
    cetp_effective_mld = round(cetp_capacity_mld * utilization_factor, 2)
    domestic_gap = round(max(0.0, domestic_effluent_mld - stp_effective_mld), 2)
    industrial_gap = round(max(0.0, industrial_effluent_mld - cetp_effective_mld), 2)
    combined_gap = round(domestic_gap + industrial_gap, 2)
    immediate_gap = round(max(0.0, sewage_mld - stp_effective_mld), 2)
    gap_after_planned = round(max(0.0, sewage_mld - (stp_effective_mld + planned_mld)), 2)

    return {
        "sewage_mld": round(sewage_mld, 2),
        "domestic_effluent_mld": round(domestic_effluent_mld, 2),
        "industrial_effluent_mld": round(industrial_effluent_mld, 2),
        "installed_stp_mld": round(installed_mld, 2),
        "effective_stp_mld": stp_effective_mld,
        "cetp_capacity_mld": round(cetp_capacity_mld, 2),
        "effective_cetp_mld": cetp_effective_mld,
        "domestic_gap_mld": domestic_gap,
        "industrial_gap_mld": industrial_gap,
        "combined_gap_mld": combined_gap,
        "planned_stp_mld": round(planned_mld, 2),
        "immediate_gap_mld": immediate_gap,
        "gap_after_planned_mld": gap_after_planned,
        "utilization_factor": round(utilization_factor, 3),
        "reference": meta.get("citation", "CPCB/CGWB baseline"),
    }


# -- Main Agent Class ----------------------------------------------------------

class RiverQualityAgent:
    """
    Main River Quality Agent.

    Usage:
        agent = RiverQualityAgent()
        report = agent.run_city("Kanpur")
        all_reports = agent.run_all_cities()
    """

    def __init__(self,
                 cpcb_api_key:   Optional[str] = None,
                 use_simulation: bool = True):
        self.cpcb_fetcher   = CPCBWaterFetcher(cpcb_api_key)
        self.sim_fetcher    = SimulatedWaterFetcher()
        self.kb             = KnowledgeEngine()
        self.use_simulation = use_simulation
        logger.info("RiverQualityAgent initialised - "
                    f"CPCB API={'yes' if cpcb_api_key else 'no'}, "
                    f"Simulation={use_simulation}")

    def _fetch_readings(self, city: str) -> WaterReading:
        city_meta   = CITIES[city]
        station_id  = city_meta["cpcb_water_station"]

        raw = self.cpcb_fetcher.fetch_station(station_id)
        if raw:
            logger.info(f"  [{city}] CPCB WQM data received")
            return self._parse_cpcb_water(city, raw)

        # Ground simulation in historical PDF data if available
        if self.use_simulation:
            hist_do = self.kb.get_city_water_history(city, "do")
            if hist_do["samples"] > 0:
                logger.info(f"  [{city}] Grounding simulation in {hist_do['samples']} historical PDF records")
                # Create a grounded reading using historical averages
                base = self.sim_fetcher.get_reading(city)
                
                # Update base with historical averages where available
                params = ["do", "bod", "ph", "fecal_coliforms", "chromium", "arsenic", "fluoride", "nitrate"]
                for p in params:
                    h = self.kb.get_city_water_history(city, p)
                    if h["avg"] is not None:
                        setattr(base, p, h["avg"])
                
                # Apply monsoonal dilution / summer concentration adjustments dynamically
                from datetime import datetime
                month = datetime.now().month
                if month in [7, 8, 9]:  # Monsoon season - Dilution
                    if base.do is not None: base.do = round(base.do * 1.2, 2)
                    if base.bod is not None: base.bod = round(max(0.5, base.bod * 0.7), 2)
                    if base.fecal_coliforms is not None: base.fecal_coliforms = round(base.fecal_coliforms * 0.6)
                    if base.total_nitrogen is not None: base.total_nitrogen = round(base.total_nitrogen * 0.75, 2)
                    if base.cadmium is not None: base.cadmium = round(base.cadmium * 0.8, 5)
                    base.data_quality = "grounded_monsoon_diluted"
                elif month in [4, 5, 6]:  # Dry Summer - Concentration
                    if base.do is not None: base.do = round(max(0.2, base.do * 0.7), 2)
                    if base.bod is not None: base.bod = round(base.bod * 1.3, 2)
                    if base.fecal_coliforms is not None: base.fecal_coliforms = round(base.fecal_coliforms * 1.4)
                    if base.total_nitrogen is not None: base.total_nitrogen = round(base.total_nitrogen * 1.35, 2)
                    if base.cadmium is not None: base.cadmium = round(base.cadmium * 1.25, 5)
                    base.data_quality = "grounded_summer_concentrated"
                
                base.source = "knowledge_base_grounded"
                return base

            logger.warning(f"  [{city}] Using simulated water data (no historical records found)")
            return self.sim_fetcher.get_reading(city)

        city_meta = CITIES[city]
        return WaterReading(city=city, river=city_meta["river"],
                            station_id=station_id, timestamp=timestamp_now(),
                            source="none", data_quality="missing")

    def _parse_cpcb_water(self, city: str, raw: dict) -> WaterReading:
        """Parse CPCB WQM API response. Adjust keys to match live schema."""
        data = raw.get("data", {})
        city_meta = CITIES[city]
        return WaterReading(
            city            = city,
            river           = city_meta["river"],
            station_id      = city_meta["cpcb_water_station"],
            timestamp       = data.get("observedDate", timestamp_now()),
            do              = data.get("DO"),
            bod             = data.get("BOD"),
            cod             = data.get("COD"),
            ph              = data.get("pH"),
            tds             = data.get("TDS"),
            nitrate         = data.get("Nitrate"),
            fecal_coliforms = data.get("FaecalColiform"),
            chromium        = data.get("Chromium"),
            arsenic         = data.get("Arsenic"),
            fluoride        = data.get("Fluoride"),
            total_nitrogen  = data.get("TotalNitrogen"),
            cadmium         = data.get("Cadmium"),
            source          = "cpcb_wqm",
            data_quality    = "good",
        )

    def run_city(self, city: str) -> CityWaterReport:
        """Run the full water quality pipeline for a single city."""
        if city not in CITIES:
            raise ValueError(f"City '{city}' not found.")

        city_meta = CITIES[city]
        logger.info(f"Running River Quality check for {city} - "
                    f"{city_meta['river']} ({city_meta['river_basin']} basin)")

        # 1. Fetch readings
        readings = self._fetch_readings(city)

        # 2. Calculate WQI
        water_params = {
            k: v for k, v in {
                "do":             readings.do,
                "bod":            readings.bod,
                "fecal_coliforms":readings.fecal_coliforms,
                "ph":             readings.ph,
                "nitrate":        readings.nitrate,
                "tds":            readings.tds,
                "chromium":       readings.chromium,
                "arsenic":        readings.arsenic,
                "fluoride":       readings.fluoride,
                "total_nitrogen": readings.total_nitrogen,
                "cadmium":        readings.cadmium,
            }.items() if v is not None
        }
        wqi_result = calculate_wqi(water_params)

        # 3. GHG estimation (water-climate bridge)
        ghg = estimate_water_ghg(city, readings)

        # 4. Groundwater risk
        gw = assess_groundwater(city, readings)

        # 5. Alerts
        alerts = check_water_alerts(city, readings)
        if alerts:
            for a in alerts:
                logger.warning(f"  WATER ALERT [{a.severity.upper()}] "
                               f"{a.parameter}: {a.message[:60]}...")

        # 6. Data completeness
        completeness = len(water_params) / 9.0
        treatment_gap = compute_treatment_capacity_gap(city, readings)

        report = CityWaterReport(
            city               = city,
            state              = city_meta["state"],
            river              = city_meta["river"],
            river_basin        = city_meta["river_basin"],
            timestamp          = readings.timestamp,
            readings           = readings,
            wqi                = wqi_result.get("wqi") or 0,
            wqi_category       = wqi_result.get("category", "Unknown"),
            sub_scores         = wqi_result.get("sub_scores", {}),
            primary_pollutant  = get_dominant_water_pollutant(readings),
            pollution_source   = city_meta["primary_water_source"],
            ghg_emissions      = ghg,
            groundwater        = gw,
            treatment_gap      = treatment_gap,
            alerts             = alerts,
            cpcb_priority      = CPCB_PRIORITY_MAP.get(city, "Unclassified"),
            namami_gange       = city in NAMAMI_GANGE_CITIES,
            data_completeness  = round(completeness, 2),
        )

        logger.info(f"  [{city}] WQI={report.wqi} ({report.wqi_category}) "
                    f"DO={readings.do} BOD={readings.bod} "
                    f"Gap={treatment_gap['immediate_gap_mld']}MLD "
                    f"GHG={ghg.total_co2e_annual}t CO2e/yr  "
                    f"Alerts={len(alerts)}")
        return report

    def run_all_cities(self, delay_seconds: float = 0.5) -> list[CityWaterReport]:
        """Run water quality check for all 20 cities."""
        logger.info(f"Starting water quality scan for all {len(CITIES)} cities...")
        reports = []
        for i, city in enumerate(CITIES.keys(), 1):
            logger.info(f"[{i}/{len(CITIES)}] Processing {city}")
            try:
                report = self.run_city(city)
                reports.append(report)
            except Exception as e:
                logger.error(f"Failed {city}: {e}")
            if delay_seconds > 0:
                time.sleep(delay_seconds)

        total_ghg = sum(r.ghg_emissions.total_co2e_annual
                        for r in reports if r.ghg_emissions)
        logger.info(f"\nScan complete - {len(reports)} cities")
        logger.info(f"  Total GHG from water pollution: {total_ghg:,.0f} t CO2e/yr")
        logger.info(f"  Critical alerts: "
                    f"{sum(1 for r in reports for a in r.alerts if a.severity=='critical')}")
        return reports

    def get_ranked_cities(self, reports: list[CityWaterReport]) -> list[dict]:
        """Rank cities by WQI, worst first."""
        ranked = sorted(reports, key=lambda r: r.wqi, reverse=True)
        return [
            {
                "rank":          i + 1,
                "city":          r.city,
                "river":         r.river,
                "wqi":           r.wqi,
                "category":      r.wqi_category,
                "do_mgl":        r.readings.do,
                "bod_mgl":       r.readings.bod,
                "priority":      r.cpcb_priority,
                "ghg_co2e_yr":   r.ghg_emissions.total_co2e_annual
                                 if r.ghg_emissions else 0,
                "namami_gange":  r.namami_gange,
                "alerts":        len(r.alerts),
            }
            for i, r in enumerate(ranked)
        ]


# -- Quick demo -----------------------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*65)
    print("  MAICRAS-India  |  River Quality Agent  |  Demo Run")
    print("="*65 + "\n")

    agent = RiverQualityAgent(use_simulation=True)
    all_reports = agent.run_all_cities(delay_seconds=0)

    # Rankings
    print("\n-- River Quality Rankings (worst WQI first) ------------------")
    print(f"{'#':<4} {'City':<20} {'River':<16} {'WQI':<6} "
          f"{'Category':<14} {'DO':>5} {'BOD':>6} {'GHG t/yr':>10}")
    print("-" * 84)

    for row in agent.get_ranked_cities(all_reports):
        print(f"{row['rank']:<4} {row['city']:<20} {row['river']:<16} "
              f"{row['wqi']:<6.1f} {row['category']:<14} "
              f"{str(row['do_mgl'])+'mg':>5} "
              f"{str(row['bod_mgl'])+'mg':>6} "
              f"{row['ghg_co2e_yr']:>10,.0f}")

    # GHG summary
    print("\n-- GHG Emissions from Water Pollution (Climate Feedback) ------")
    total = sum(r.ghg_emissions.total_co2e_annual
                for r in all_reports if r.ghg_emissions)
    print(f"  Total CO2e from 20-city water pollution: {total:,.0f} tonnes/year")
    print(f"  approx equivalent to {round(total/2.3):,} cars on road annually")

    top_ghg = sorted(all_reports,
                     key=lambda r: r.ghg_emissions.total_co2e_annual
                     if r.ghg_emissions else 0, reverse=True)[:5]
    print("\n  Top 5 GHG-emitting cities (water):")
    for r in top_ghg:
        g = r.ghg_emissions
        if g:
            print(f"    {r.city:<20} CH4: {g.ch4_co2_equivalent:>7,.0f} t + "
                  f"N2O: {g.n2o_co2_equivalent:>6,.0f} t = "
                  f"{g.total_co2e_annual:>8,.0f} t CO2e/yr")

    # Critical alerts
    all_alerts = [a for r in all_reports for a in r.alerts
                  if a.severity in ("critical", "emergency")]
    if all_alerts:
        print(f"\n-- Critical Water Alerts ({len(all_alerts)}) -----------------------")
        for a in all_alerts[:6]:
            print(f"  [{a.severity.upper()}] {a.city} | {a.parameter}: "
                  f"{a.observed_value} (limit {a.safe_limit})")
            print(f"    Action: {a.action[:70]}")
