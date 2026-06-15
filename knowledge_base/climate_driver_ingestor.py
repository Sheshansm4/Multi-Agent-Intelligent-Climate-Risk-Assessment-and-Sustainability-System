# -----------------------------------------------------------------------------
# MAICRAS-India | climate_driver_ingestor.py
#
# Stores city-level climate driver indicators grounded in existing AQI history,
# water/municipal baselines, and source-category metadata.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import get_logger


logger = get_logger("ClimateDriverIngestor")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")


DRIVER_SOURCES = {
    "co2": {
        "citation": "IPCC AR6 WGIII; India BUR-3 / National GHG Inventory sector framing",
        "description": "CO2 proxy from urban population and dominant fossil-fuel sector source.",
    },
    "ch4": {
        "citation": "IPCC 2019 Refinement wastewater guidance; CPCB STP/sewage baselines",
        "description": "Methane estimate from untreated sewage organic load.",
    },
    "n2o": {
        "citation": "IPCC 2019 Refinement wastewater guidance; CPCB/STP nitrogen-load method",
        "description": "Nitrous oxide estimate from wastewater nitrogen cycling.",
    },
    "black_carbon": {
        "citation": "MoES/NCAP short-lived climate pollutant framing; CPCB PM2.5 telemetry",
        "description": "Black carbon risk proxy from PM2.5 and combustion-heavy source category.",
    },
    "tropospheric_o3": {
        "citation": "CPCB NAAQS ozone monitoring; IPCC AR6 short-lived climate forcer framing",
        "description": "Tropospheric ozone climate-health proxy from AQI ozone observations.",
    },
    "hfcs": {
        "citation": "India Cooling Action Plan; Kigali Amendment HFC phase-down framing",
        "description": "HFC cooling-demand proxy from population and urban heat sensitivity.",
    },
}


COMBUSTION_SOURCE_WEIGHTS = {
    "thermal": 1.35,
    "coal": 1.35,
    "brick": 1.30,
    "biomass": 1.25,
    "crop": 1.25,
    "diesel": 1.20,
    "transport": 1.15,
    "vehicles": 1.15,
    "industry": 1.10,
    "industrial": 1.10,
    "dust": 0.85,
}


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS climate_driver_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                state TEXT,
                timestamp TEXT NOT NULL,
                driver TEXT NOT NULL,
                sector TEXT,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                method TEXT,
                source TEXT,
                citation TEXT,
                UNIQUE(city, timestamp, driver, sector)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS climate_driver_sources (
                driver TEXT PRIMARY KEY,
                description TEXT,
                citation TEXT
            )
            """
        )
        conn.executemany(
            """
            INSERT OR REPLACE INTO climate_driver_sources
            (driver, description, citation)
            VALUES (?, ?, ?)
            """,
            [
                (driver, meta["description"], meta["citation"])
                for driver, meta in DRIVER_SOURCES.items()
            ],
        )


def _avg_air(city: str, pollutant: str) -> float:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT AVG(avg_value)
            FROM air_history
            WHERE city = ? AND pollutant_id = ? AND avg_value IS NOT NULL
            """,
            (city, pollutant),
        ).fetchone()
    return float(row[0] or 0.0)


def _source_weight(source: str) -> float:
    source_l = (source or "").lower()
    weights = [weight for key, weight in COMBUSTION_SOURCE_WEIGHTS.items() if key in source_l]
    return max(weights) if weights else 1.0


def _bounded(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, value)), 3)


def _water_ghg(meta: dict) -> tuple[float, float]:
    """Estimate CH4 and N2O CO2e/year from untreated sewage load."""
    sewage_mld = float(meta.get("sewage_mld") or 0.0)
    stp_capacity_mld = float(meta.get("stp_capacity_mld") or 0.0)
    untreated_mld = max(0.0, sewage_mld - stp_capacity_mld)

    # Conservative city wastewater assumptions aligned with the river agent.
    bod_mg_l = 5.0
    total_n_mg_l = 10.0
    # 1 MLD at 1 mg/L equals 1 kg/day.
    bod_load_kgd = untreated_mld * bod_mg_l
    n_load_kgd = untreated_mld * total_n_mg_l

    ch4_kgd = bod_load_kgd * 0.25 * 0.30 * 0.25 * 0.90
    n2o_kgd = n_load_kgd * 0.005
    ch4_co2e = ch4_kgd * 365.0 * 28.0 / 1000.0
    n2o_co2e = n2o_kgd * 365.0 * 265.0 / 1000.0
    return round(ch4_co2e, 3), round(n2o_co2e, 3)


def build_city_drivers(city: str, meta: dict, timestamp: str) -> list[tuple]:
    source = meta.get("primary_air_source", "mixed")
    weight = _source_weight(source)
    population_m = float(meta.get("population") or 0) / 1_000_000.0

    pm25 = _avg_air(city, "pm2_5")
    o3 = _avg_air(city, "ozone")

    ch4_co2e, n2o_co2e = _water_ghg(meta)

    co2_proxy = _bounded((population_m * 18.0 * weight) + (pm25 / 8.0))
    black_carbon_proxy = _bounded((pm25 / 2.5) * weight)
    ozone_proxy = _bounded(o3 / 2.0)
    hfc_proxy = _bounded((population_m * 10.0) + (1.25 if "urban" in source else 0.0) + (pm25 / 30.0))

    state = meta.get("state")
    return [
        (
            city,
            state,
            timestamp,
            "co2",
            "energy_transport_industry",
            co2_proxy,
            "proxy_index_0_100",
            "population x dominant fossil-source weight + PM2.5 combustion signal",
            "city_metadata_and_air_history",
            DRIVER_SOURCES["co2"]["citation"],
        ),
        (
            city,
            state,
            timestamp,
            "ch4",
            "wastewater_solid_waste",
            ch4_co2e,
            "tCO2e/year",
            "untreated sewage MLD x BOD load x methane conversion factor",
            "municipal_baselines",
            DRIVER_SOURCES["ch4"]["citation"],
        ),
        (
            city,
            state,
            timestamp,
            "n2o",
            "wastewater_agriculture",
            n2o_co2e,
            "tCO2e/year",
            "untreated sewage MLD x nitrogen load x N2O emission factor",
            "municipal_baselines",
            DRIVER_SOURCES["n2o"]["citation"],
        ),
        (
            city,
            state,
            timestamp,
            "black_carbon",
            "diesel_biomass_industry",
            black_carbon_proxy,
            "proxy_index_0_100",
            "PM2.5 historical mean x combustion-heavy source weight",
            "air_history",
            DRIVER_SOURCES["black_carbon"]["citation"],
        ),
        (
            city,
            state,
            timestamp,
            "tropospheric_o3",
            "photochemical_ozone",
            ozone_proxy,
            "proxy_index_0_100",
            "historical ozone mean scaled to climate-health proxy",
            "air_history",
            DRIVER_SOURCES["tropospheric_o3"]["citation"],
        ),
        (
            city,
            state,
            timestamp,
            "hfcs",
            "cooling_refrigerants",
            hfc_proxy,
            "proxy_index_0_100",
            "population cooling-demand proxy with heat/pollution stress",
            "city_metadata",
            DRIVER_SOURCES["hfcs"]["citation"],
        ),
    ]


def ingest_climate_drivers() -> int:
    init_db()
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    rows = []
    for city, meta in CITIES.items():
        rows.extend(build_city_drivers(city, meta, timestamp))

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.executemany(
            """
            INSERT OR REPLACE INTO climate_driver_history
            (city, state, timestamp, driver, sector, value, unit, method, source, citation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()

    logger.info(f"Stored {len(rows)} climate-driver rows for {len(CITIES)} cities")
    return len(rows)


if __name__ == "__main__":
    inserted = ingest_climate_drivers()
    print(f"Stored climate driver rows: {inserted}")
