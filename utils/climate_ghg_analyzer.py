# -----------------------------------------------------------------------------
# MAICRAS-India | climate_ghg_analyzer.py
#
# Reads greenhouse-gas climate drivers from climate_driver_history when present.
# Falls back to the official Climate TRACE city_ghg_inventory reconstruction.
# -----------------------------------------------------------------------------

from __future__ import annotations

import os
import sqlite3
from typing import Any


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")

DRIVER_LABELS = {
    "co2": "CO2",
    "co2e_100yr": "CO2e 100-year",
    "ch4": "Methane (CH4)",
    "n2o": "Nitrous Oxide (N2O)",
    "black_carbon": "Black Carbon",
    "tropospheric_o3": "Tropospheric Ozone",
    "hfcs": "HFC Refrigerants",
}

SECTOR_MITIGATIONS = {
    "energy_transport_industry": [
        "Shift municipal fleets and high-mileage public transport to electric/clean fuels.",
        "Prioritize industrial energy efficiency, cleaner boilers, and renewable electricity procurement.",
    ],
    "wastewater_solid_waste": [
        "Capture methane through covered anaerobic treatment, biogas recovery, and landfill gas systems.",
        "Reduce untreated sewage discharge through STP/CETP capacity closure and drain interception.",
    ],
    "wastewater_agriculture": [
        "Improve nitrification-denitrification controls in wastewater treatment.",
        "Reduce excess nitrogen loading from sewage and agricultural runoff using wetlands and nutrient management.",
    ],
    "diesel_biomass_industry": [
        "Cut diesel generator use, open burning, biomass burning, and high-emitting brick/industrial combustion.",
        "Use clean construction equipment standards and black-carbon focused enforcement during winter stagnation.",
    ],
    "photochemical_ozone": [
        "Reduce NOx and VOC precursors from transport, industries, solvents, and fuel evaporation.",
        "Coordinate ozone controls with heat-risk advisories because ozone formation rises under hot stagnant conditions.",
    ],
    "cooling_refrigerants": [
        "Use low-GWP refrigerants and enforce leak detection in commercial cooling.",
        "Adopt passive cooling, cool roofs, district cooling, and efficient AC standards to reduce HFC demand.",
    ],
}

GROUNDING_SOURCES = {
    "IPCC AR6": "IPCC AR6 identifies CO2, CH4, N2O, aerosols/black carbon, ozone precursors, and halogenated gases as climate forcers.",
    "India BUR": "India BUR/National GHG Inventory frames national emissions across energy, industrial processes, agriculture, waste, and land-use sectors.",
    "IPCC 2019 Refinement": "IPCC wastewater guidance supports CH4 and N2O estimates from organic and nitrogen loads.",
    "India Cooling Action Plan": "ICAP and Kigali Amendment framing support HFC/cooling-demand mitigation.",
}


def get_city_ghg_profile(city: str) -> dict[str, Any]:
    official = get_city_official_ghg_inventory(city)
    rows = _latest_driver_rows(city)
    if not rows:
        return {
            "city": city,
            "available": official["available"],
            "official_inventory_available": official["available"],
            "official_inventory": official,
            "reason": "No climate driver or official inventory rows found for city",
            "drivers": [],
        }

    drivers = []
    for row in rows:
        driver, sector, value, unit, method, source, citation, timestamp = row
        value = float(value or 0.0)
        drivers.append(
            {
                "driver": driver,
                "label": DRIVER_LABELS.get(driver, driver),
                "sector": sector,
                "value": round(value, 3),
                "unit": unit,
                "method": method,
                "source": source,
                "citation": citation,
                "timestamp": timestamp,
                "pressure_score": _driver_pressure_score(driver, value, unit),
            }
        )

    drivers = sorted(drivers, key=lambda d: d["pressure_score"], reverse=True)
    total_known_co2e = sum(d["value"] for d in drivers if d["unit"] == "tCO2e/year")
    climate_pressure_score = round(sum(d["pressure_score"] for d in drivers) / max(1, len(drivers)), 1)
    top = drivers[:3]

    return {
        "city": city,
        "available": True,
        "official_inventory_available": official["available"],
        "official_inventory": official,
        "timestamp": drivers[0]["timestamp"],
        "climate_pressure_score": climate_pressure_score,
        "climate_pressure_category": _pressure_category(climate_pressure_score),
        "known_water_waste_co2e_tpy": round(total_known_co2e, 2),
        "top_drivers": top,
        "drivers": drivers,
        "affected_sectors": sorted({d["sector"] for d in top if d.get("sector")}),
        "mitigations": _mitigations(top),
        "reasoning": _reasoning(city, climate_pressure_score, top, total_known_co2e),
        "grounding_sources": GROUNDING_SOURCES,
    }


def get_city_official_ghg_inventory(city: str) -> dict[str, Any]:
    """Return latest official/reported city GHG inventory, if loaded."""
    if not os.path.exists(DB_PATH):
        return {"available": False, "rows": []}
    with sqlite3.connect(DB_PATH) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_inventory'"
        ).fetchone()
        if not table_exists:
            return {"available": False, "rows": [], "reason": "city_ghg_inventory table not created"}
        rows = conn.execute(
            """
            SELECT inventory_year, sector, subsector, scope, gas, co2e_total_ton,
                   methodology, data_quality, source, citation, source_url
            FROM city_ghg_inventory
            WHERE city = ?
              AND inventory_year = (
                  SELECT MAX(inventory_year)
                  FROM city_ghg_inventory
                  WHERE city = ?
              )
            ORDER BY co2e_total_ton DESC
            """,
            (city, city),
        ).fetchall()
    if not rows:
        return {"available": False, "rows": [], "reason": "No official city GHG inventory loaded"}
    records = [
        {
            "inventory_year": row[0],
            "sector": row[1],
            "subsector": row[2],
            "scope": row[3],
            "gas": row[4],
            "co2e_total_ton": round(float(row[5] or 0.0), 2),
            "methodology": row[6],
            "data_quality": row[7],
            "source": row[8],
            "citation": row[9],
            "source_url": row[10],
        }
        for row in rows
    ]
    return {
        "available": True,
        "inventory_year": records[0]["inventory_year"],
        "total_co2e_ton": round(sum(r["co2e_total_ton"] for r in records), 2),
        "rows": records,
        "top_sectors": records[:5],
    }


def _latest_driver_rows(city: str) -> list[tuple]:
    if not os.path.exists(DB_PATH):
        return []
    with sqlite3.connect(DB_PATH) as conn:
        table_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='climate_driver_history'"
        ).fetchone()
        if not table_exists:
            return _latest_inventory_driver_rows(conn, city)
        return conn.execute(
            """
            SELECT driver, sector, value, unit, method, source, citation, timestamp
            FROM climate_driver_history
            WHERE city = ?
              AND timestamp = (
                  SELECT MAX(timestamp)
                  FROM climate_driver_history
                  WHERE city = ?
              )
            """,
            (city, city),
        ).fetchall()


def _latest_inventory_driver_rows(conn: sqlite3.Connection, city: str) -> list[tuple]:
    """Fallback driver rows derived from the latest Climate TRACE inventory."""
    table_exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='city_ghg_inventory'"
    ).fetchone()
    if not table_exists:
        return []

    latest_year = conn.execute(
        "SELECT MAX(inventory_year) FROM city_ghg_inventory WHERE city = ?",
        (city,),
    ).fetchone()[0]
    if latest_year is None:
        return []

    rows = conn.execute(
        """
        SELECT gas, sector,
               SUM(CASE
                   WHEN gas = 'co2e_100yr' THEN COALESCE(co2e_total_ton, 0)
                   WHEN gas = 'co2' THEN COALESCE(co2_ton, 0)
                   WHEN gas = 'ch4' THEN COALESCE(ch4_ton, 0)
                   WHEN gas = 'n2o' THEN COALESCE(n2o_ton, 0)
                   ELSE COALESCE(co2e_total_ton, 0)
               END) AS value,
               MAX(methodology), MAX(source), MAX(citation), MAX(retrieved_at)
        FROM city_ghg_inventory
        WHERE city = ?
          AND inventory_year = ?
          AND gas IN ('co2e_100yr', 'co2', 'ch4', 'n2o')
        GROUP BY gas, sector
        HAVING value > 0
        ORDER BY value DESC
        """,
        (city, latest_year),
    ).fetchall()

    converted = []
    for gas, sector, value, methodology, source, citation, retrieved_at in rows:
        unit = "tCO2e/year" if gas in {"co2e_100yr", "co2"} else "t/year"
        converted.append(
            (
                gas,
                sector,
                float(value or 0.0),
                unit,
                methodology or "Climate TRACE city inventory fallback",
                source or "Climate TRACE",
                citation or "Climate TRACE API v7 city/FUA emissions",
                str(latest_year),
            )
        )
    return converted


def _driver_pressure_score(driver: str, value: float, unit: str) -> float:
    if unit == "proxy_index_0_100":
        return max(0.0, min(100.0, value))
    if driver == "ch4":
        return max(0.0, min(100.0, value / 15.0))
    if driver == "n2o":
        return max(0.0, min(100.0, value / 60.0))
    return max(0.0, min(100.0, value / 75.0))


def _pressure_category(score: float) -> str:
    if score >= 70:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 30:
        return "Elevated"
    return "Managed"


def _mitigations(top_drivers: list[dict[str, Any]]) -> list[str]:
    actions: list[str] = []
    for driver in top_drivers:
        actions.extend(SECTOR_MITIGATIONS.get(driver.get("sector"), []))
    deduped = []
    for action in actions:
        if action not in deduped:
            deduped.append(action)
    return deduped[:6]


def _reasoning(city: str, score: float, top_drivers: list[dict[str, Any]], total_known_co2e: float) -> str:
    if not top_drivers:
        return f"{city} has no ranked greenhouse-gas climate drivers available yet."
    top_txt = ", ".join(f"{d['label']} ({d['sector']})" for d in top_drivers)
    return (
        f"{city}'s climate pressure is classified as {_pressure_category(score)} with a score of {score:.1f}. "
        f"The leading greenhouse-gas/short-lived climate-forcer signals are {top_txt}. "
        f"Known wastewater/waste CH4+N2O contribution is {total_known_co2e:,.1f} tCO2e/year where municipal baseline data is available. "
        "These indicators connect local emission sources to future heat stress, ozone formation, stagnation episodes, and water-sector methane/nitrous-oxide feedbacks."
    )
