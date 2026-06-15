# -----------------------------------------------------------------------------
# MAICRAS-India | ghg_inventory_ingestor.py
#
# Stores official/reported city greenhouse-gas inventory rows separately from
# proxy climate-driver indicators.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import sys
import unicodedata
from typing import Any

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import get_logger


logger = get_logger("GHGInventoryIngestor")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
DATA_PORTAL_AUTOCOMPLETE = "https://dataportalforcities.org/ocidi-places/api-autocomplete-cities-picker"
DATA_PORTAL_EMISSIONS = "https://dataportalforcities.org/api/emissions"
CLIMATE_TRACE_CITIES = "https://api.climatetrace.org/v7/cities"
CLIMATE_TRACE_ADMINS = "https://api.climatetrace.org/v7/admins"
CLIMATE_TRACE_EMISSIONS = "https://api.climatetrace.org/v7/sources/emissions"
CLIMATE_TRACE_GASES = ["co2e_100yr", "co2", "ch4", "n2o"]
CLIMATE_TRACE_MANUAL_FUA_MAP = {
    "Agra": {"id": "ghs-fua_7957", "name": "Agra Urban Area", "matchedName": "Agra Urban Area, IND", "country": "IND"},
    "Bidar": {"id": "ghs-fua_8792", "name": "Bidar Urban Area", "matchedName": "Bidar Urban Area, IND", "country": "IND"},
    "Bhubaneswar": {"id": "ghs-fua_10354", "name": "Bhubaneshwar Urban Area", "matchedName": "Bhubaneshwar Urban Area, IND", "country": "IND"},
    "Loni": {"id": "ghs-fua_7466", "name": "Delhi [New Delhi] Urban Area", "matchedName": "Loni mapped to Delhi FUA", "country": "IND"},
    "Ballabgarh": {"id": "ghs-fua_7466", "name": "Delhi [New Delhi] Urban Area", "matchedName": "Ballabgarh mapped to Delhi FUA", "country": "IND"},
    "Sonipat": {"id": "ghs-fua_7466", "name": "Delhi [New Delhi] Urban Area", "matchedName": "Sonipat mapped to Delhi FUA", "country": "IND"},
    "Mullanpur": {"id": "ghs-fua_6781", "name": "Chandigarh Urban Area", "matchedName": "Mullanpur mapped to Chandigarh FUA", "country": "IND"},
    "Dispur": {"id": "ghs-fua_10496", "name": "Guwahati Urban Area", "matchedName": "Dispur mapped to Guwahati FUA", "country": "IND"},
    "Byrnihat": {"id": "ghs-fua_10496", "name": "Guwahati Urban Area", "matchedName": "Byrnihat mapped to Guwahati FUA", "country": "IND"},
    "Byrnihat (Meghalaya)": {"id": "ghs-fua_10496", "name": "Guwahati Urban Area", "matchedName": "Byrnihat mapped to Guwahati FUA", "country": "IND"},
    "Singtam": {"id": "ghs-fua_10340", "name": "Gangtok Urban Area", "matchedName": "Singtam mapped to Gangtok FUA", "country": "IND"},
}
CLIMATE_TRACE_ADMIN_AREA_MAP = {
    "Hanumangarh": {
        "id": "IND.29.16_1",
        "name": "Hanumangarh District",
        "matchedName": "Hanumangarh District, Rajasthan State, IND",
        "country": "IND",
    },
    "Itanagar": {
        "id": "Z07.3.12_1",
        "name": "Papum Pare District",
        "matchedName": "Itanagar mapped to Papum Pare District, Arunachal Pradesh State, IND",
        "country": "IND",
    },
    "Naharlagun": {
        "id": "Z07.3.12_1",
        "name": "Papum Pare District",
        "matchedName": "Naharlagun mapped to Papum Pare District, Arunachal Pradesh State, IND",
        "country": "IND",
    },
    "Kohima": {
        "id": "IND.24.3_1",
        "name": "Kohima District",
        "matchedName": "Kohima District, Nagaland State, IND",
        "country": "IND",
    },
    "Lunglei": {
        "id": "IND.23.5_1",
        "name": "Lunglei District",
        "matchedName": "Lunglei District, Mizoram State, IND",
        "country": "IND",
    },
}

REQUIRED_COLUMNS = {
    "city",
    "year",
    "sector",
    "co2e_total_ton",
    "source",
    "citation",
}


def ensure_schema() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS city_ghg_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                state TEXT,
                country TEXT DEFAULT 'India',
                inventory_year INTEGER NOT NULL,
                reporting_year INTEGER,
                sector TEXT NOT NULL,
                subsector TEXT,
                scope TEXT,
                gas TEXT,
                co2e_total_ton REAL NOT NULL,
                co2_ton REAL,
                ch4_ton REAL,
                n2o_ton REAL,
                hfc_ton REAL,
                activity_value REAL,
                activity_unit TEXT,
                methodology TEXT,
                data_quality TEXT,
                source TEXT NOT NULL,
                citation TEXT NOT NULL,
                source_url TEXT,
                retrieved_at TEXT DEFAULT CURRENT_TIMESTAMP,
                raw_payload TEXT,
                UNIQUE(city, inventory_year, sector, subsector, scope, gas, source)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_city_ghg_city_year ON city_ghg_inventory(city, inventory_year)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_city_ghg_sector ON city_ghg_inventory(sector)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS city_ghg_timeseries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                state TEXT,
                country TEXT DEFAULT 'India',
                inventory_year INTEGER NOT NULL,
                month INTEGER,
                sector TEXT NOT NULL,
                subsector TEXT,
                gas TEXT NOT NULL,
                emissions_quantity_ton REAL NOT NULL,
                unit TEXT DEFAULT 'tonnes/year_or_month',
                methodology TEXT,
                data_quality TEXT,
                source TEXT NOT NULL,
                citation TEXT NOT NULL,
                source_url TEXT,
                retrieved_at TEXT DEFAULT CURRENT_TIMESTAMP,
                raw_payload TEXT,
                UNIQUE(city, inventory_year, month, sector, subsector, gas, source)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_city_ghg_ts_city_year ON city_ghg_timeseries(city, inventory_year)")


def ingest_csv(path: str) -> int:
    ensure_schema()
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = set(reader.fieldnames or [])
        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ValueError(f"Missing required columns in {path}: {sorted(missing)}")
        rows = [_normalize_row(row) for row in reader]
    return insert_rows(rows)


def ingest_json(path: str) -> int:
    ensure_schema()
    with open(path, encoding="utf-8") as f:
        payload = json.load(f)
    if isinstance(payload, dict):
        payload = payload.get("rows") or payload.get("data") or [payload]
    rows = [_normalize_row(row) for row in payload]
    return insert_rows(rows)


def insert_rows(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    fields = [
        "city",
        "state",
        "country",
        "inventory_year",
        "reporting_year",
        "sector",
        "subsector",
        "scope",
        "gas",
        "co2e_total_ton",
        "co2_ton",
        "ch4_ton",
        "n2o_ton",
        "hfc_ton",
        "activity_value",
        "activity_unit",
        "methodology",
        "data_quality",
        "source",
        "citation",
        "source_url",
        "raw_payload",
    ]
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            f"""
            INSERT OR REPLACE INTO city_ghg_inventory
            ({", ".join(fields)})
            VALUES ({", ".join("?" for _ in fields)})
            """,
            [tuple(row.get(field) for field in fields) for row in rows],
        )
        logger.info("Inserted city GHG inventory rows: %s", conn.total_changes)
        return int(conn.total_changes)


def fetch_data_portal_for_configured_cities(limit: int | None = None) -> dict[str, Any]:
    """Fetch official Data Portal for Cities emissions where the public API has valid rows."""
    ensure_schema()
    inserted = 0
    attempted = 0
    matched_places = {}
    unavailable = {}
    cities = list(CITIES.keys())[:limit] if limit else list(CITIES.keys())

    for city in cities:
        attempted += 1
        place = _find_india_place(city)
        if not place:
            unavailable[city] = "No India place match in Data Portal autocomplete"
            continue
        matched_places[city] = place
        payload = _fetch_data_portal_emissions(place["id"])
        if not payload:
            unavailable[city] = f"Autocomplete place {place['id']} has no /api/emissions inventory"
            continue
        rows = _data_portal_payload_to_rows(city, payload)
        inserted += insert_rows(rows)

    return {
        "attempted": attempted,
        "inserted": inserted,
        "matched_places": matched_places,
        "unavailable": unavailable,
    }


def fetch_climate_trace_for_configured_cities(
    start_year: int = 2021,
    end_year: int = 2025,
    limit: int | None = None,
    city_names: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch Climate TRACE modelled city/FUA historical GHG data for configured cities."""
    ensure_schema()
    cities = city_names if city_names else list(CITIES.keys())
    cities = cities[:limit] if limit else cities
    inserted_inventory = 0
    inserted_timeseries = 0
    matched = {}
    unavailable = {}

    for city in cities:
        location_kind = "city"
        location = _find_climate_trace_city(city)
        if not location:
            location_kind = "admin"
            location = _find_climate_trace_admin(city)
        if not location:
            unavailable[city] = "No India FUA or admin-area match in Climate TRACE"
            continue
        matched[city] = {"kind": location_kind, **location}
        for year in range(start_year, end_year + 1):
            for gas in CLIMATE_TRACE_GASES:
                payload = _fetch_climate_trace_emissions(location["id"], year, gas, location_kind)
                if not payload:
                    continue
                inventory_rows, ts_rows = _climate_trace_payload_to_rows(city, payload, gas, location_kind, location)
                inserted_inventory += insert_rows(inventory_rows)
                inserted_timeseries += insert_timeseries_rows(ts_rows)

    return {
        "attempted_cities": len(cities),
        "matched_cities": len(matched),
        "inserted_inventory_rows": inserted_inventory,
        "inserted_timeseries_rows": inserted_timeseries,
        "matched": matched,
        "unavailable": unavailable,
    }


def insert_timeseries_rows(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    fields = [
        "city",
        "state",
        "country",
        "inventory_year",
        "month",
        "sector",
        "subsector",
        "gas",
        "emissions_quantity_ton",
        "unit",
        "methodology",
        "data_quality",
        "source",
        "citation",
        "source_url",
        "raw_payload",
    ]
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            f"""
            INSERT OR REPLACE INTO city_ghg_timeseries
            ({", ".join(fields)})
            VALUES ({", ".join("?" for _ in fields)})
            """,
            [tuple(row.get(field) for field in fields) for row in rows],
        )
        return int(conn.total_changes)


def _find_india_place(city: str) -> dict[str, Any] | None:
    aliases = {
        "Mumbai": ["Mumbai", "Greater Mumbai"],
        "Bengaluru": ["Bengaluru", "Bangalore"],
        "Ahmedabad": ["Ahmedabad", "Ahmadabad"],
    }
    queries = aliases.get(city, [city])
    for query in queries:
        response = requests.get(DATA_PORTAL_AUTOCOMPLETE, params={"q": query}, timeout=30)
        response.raise_for_status()
        for item in response.json():
            label = item.get("label", "")
            value = item.get("value", "")
            if "India" not in label:
                continue
            match = re.search(r"\((\d+)\)", value)
            if not match:
                continue
            return {"id": int(match.group(1)), "value": value, "label": label}
    return None


def _find_climate_trace_city(city: str) -> dict[str, Any] | None:
    if city in CLIMATE_TRACE_MANUAL_FUA_MAP:
        return CLIMATE_TRACE_MANUAL_FUA_MAP[city]

    aliases = {
        "Mumbai": ["Mumbai", "Greater Mumbai"],
        "Bengaluru": ["Bengaluru", "Bangalore"],
        "Ahmedabad": ["Ahmedabad", "Ahmadabad"],
        "Delhi": ["Delhi", "New Delhi"],
    }
    for query in aliases.get(city, [city]):
        response = requests.get(CLIMATE_TRACE_CITIES, params={"name": query, "limit": 10}, timeout=45)
        if response.status_code == 404:
            continue
        response.raise_for_status()
        for item in response.json():
            if item.get("country") == "IND" and _is_acceptable_climate_trace_match(city, item):
                return {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "matchedName": item.get("matchedName"),
                    "country": item.get("country"),
                }
    return None


def _find_climate_trace_admin(city: str) -> dict[str, Any] | None:
    if city in CLIMATE_TRACE_ADMIN_AREA_MAP:
        return CLIMATE_TRACE_ADMIN_AREA_MAP[city]

    response = requests.get(CLIMATE_TRACE_ADMINS, params={"name": city, "limit": 10}, timeout=45)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    for item in response.json():
        full_name = item.get("full_name") or item.get("name") or ""
        if item.get("level") == 2 and "IND" in full_name and _is_acceptable_climate_trace_match(city, item):
            return {
                "id": item.get("id"),
                "name": item.get("name") or full_name,
                "matchedName": full_name,
                "country": "IND",
            }
    return None


def _is_acceptable_climate_trace_match(city: str, item: dict[str, Any]) -> bool:
    city_tokens = _name_tokens(city)
    if not city_tokens:
        return False
    candidates = [item.get("matchedName", ""), item.get("name", ""), item.get("full_name", "")]
    candidates.extend(item.get("alternateNames") or [])
    for candidate in candidates:
        tokens = _name_tokens(candidate)
        if len(tokens) >= len(city_tokens) and tokens[: len(city_tokens)] == city_tokens:
            return True
    return False


def _name_tokens(value: str) -> list[str]:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"\[[^\]]+\]", " ", value)
    value = re.sub(r"urban area|india|ind|state of|greater", " ", value, flags=re.IGNORECASE)
    return re.findall(r"[a-z0-9]+", value.lower())


def _fetch_data_portal_emissions(place_id: int) -> dict[str, Any] | None:
    response = requests.get(DATA_PORTAL_EMISSIONS, params={"cityid": place_id, "scope": "total"}, timeout=45)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    payload = response.json()
    if not payload.get("data"):
        return None
    return payload


def _fetch_climate_trace_emissions(location_id: str, year: int, gas: str, location_kind: str = "city") -> dict[str, Any] | None:
    location_param = "gadmId" if location_kind == "admin" else "cityId"
    response = requests.get(
        CLIMATE_TRACE_EMISSIONS,
        params={location_param: location_id, "year": year, "gas": gas, "sectors": "all_no_forest"},
        timeout=60,
    )
    if response.status_code in {404, 400}:
        return None
    response.raise_for_status()
    payload = response.json()
    if not payload.get("totals"):
        return None
    return payload


def _data_portal_payload_to_rows(config_city: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for sector in payload.get("data", []):
        sector_name = sector.get("sector")
        for emission in sector.get("emissions", []):
            co2e = emission.get("co2e_total_ton")
            if co2e is None:
                continue
            rows.append(
                _normalize_row(
                    {
                        "city": config_city,
                        "state": payload.get("adm1_name"),
                        "country": payload.get("country_name"),
                        "inventory_year": payload.get("year"),
                        "sector": sector_name,
                        "subsector": emission.get("subsector"),
                        "scope": payload.get("scope"),
                        "gas": "CO2e",
                        "co2e_total_ton": co2e,
                        "activity_value": emission.get("activity_amount_mj"),
                        "activity_unit": "MJ" if emission.get("activity_amount_mj") is not None else "",
                        "methodology": "Data Portal for Cities / GPC-aligned city inventory dataset",
                        "data_quality": emission.get("notation") or "reported_or_modelled_by_source",
                        "source": "Data Portal for Cities",
                        "citation": "Global Covenant of Mayors Data Portal for Cities API",
                        "source_url": f"{DATA_PORTAL_EMISSIONS}?cityid={payload.get('cityid')}&scope=total",
                    }
                )
            )
    return rows


def _climate_trace_payload_to_rows(
    config_city: str,
    payload: dict[str, Any],
    gas: str,
    location_kind: str = "city",
    matched_location: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    location = payload.get("location", {})
    matched_location = matched_location or {}
    location_param = "gadmId" if location_kind == "admin" else "cityId"
    location_id = matched_location.get("id") or location.get(location_param)
    source_url = f"{CLIMATE_TRACE_EMISSIONS}?{location_param}={location_id}&year={{year}}&gas={gas}&sectors=all_no_forest"
    state = CITIES.get(config_city, {}).get("state", "")
    scope = "Administrative Area / District proxy" if location_kind == "admin" else "Functional Urban Area"
    methodology = (
        "Climate TRACE v7 administrative-area modelled emissions"
        if location_kind == "admin"
        else "Climate TRACE v7 Functional Urban Area modelled emissions"
    )
    data_quality = (
        "satellite/modelled estimate; district/admin-area proxy"
        if location_kind == "admin"
        else "satellite/modelled estimate"
    )
    inventory_rows = []
    timeseries_rows = []

    for summary in payload.get("sectors", {}).get("summaries", []):
        year = _payload_year(payload)
        emissions = float(summary.get("emissionsQuantity") or 0.0)
        row = {
            "city": config_city,
            "state": state,
            "country": "India",
            "inventory_year": year,
            "sector": summary.get("sector") or "total",
            "subsector": "",
            "scope": scope,
            "gas": gas,
            "co2e_total_ton": emissions if gas == "co2e_100yr" else 0.0,
            "co2_ton": emissions if gas == "co2" else None,
            "ch4_ton": emissions if gas == "ch4" else None,
            "n2o_ton": emissions if gas == "n2o" else None,
            "methodology": methodology,
            "data_quality": data_quality,
            "source": "Climate TRACE",
            "citation": "Climate TRACE API v7 city/FUA emissions",
            "source_url": source_url.format(year=year),
            "raw_payload": json.dumps({"summary": summary, "matched_location": matched_location}, ensure_ascii=True),
        }
        inventory_rows.append(_normalize_row(row))

    for point in payload.get("totals", {}).get("timeseries", []):
        timeseries_rows.append(
            {
                "city": config_city,
                "state": state,
                "country": "India",
                "inventory_year": _int(point.get("year")),
                "month": _int(point.get("month")),
                "sector": "total",
                "subsector": "",
                "gas": gas,
                "emissions_quantity_ton": float(point.get("emissionsQuantity") or 0.0),
                "unit": "tonnes/month",
                "methodology": methodology,
                "data_quality": data_quality,
                "source": "Climate TRACE",
                "citation": "Climate TRACE API v7 city/FUA monthly emissions",
                "source_url": source_url.format(year=point.get("year")),
                "raw_payload": json.dumps({"point": point, "matched_location": matched_location}, ensure_ascii=True),
            }
        )

    return inventory_rows, timeseries_rows


def _payload_year(payload: dict[str, Any]) -> int:
    ts = payload.get("totals", {}).get("timeseries", [])
    if ts:
        return _int(ts[0].get("year"))
    return 0


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    raw_payload = json.dumps(row, ensure_ascii=True)
    return {
        "city": row.get("city") or row.get("City") or row.get("municipality"),
        "state": row.get("state") or row.get("State") or row.get("region"),
        "country": row.get("country") or row.get("Country") or "India",
        "inventory_year": _int(row.get("inventory_year") or row.get("year") or row.get("Year")),
        "reporting_year": _int(row.get("reporting_year") or row.get("reportingYear")),
        "sector": row.get("sector") or row.get("Sector") or "total",
        "subsector": row.get("subsector") or row.get("Subsector") or "",
        "scope": row.get("scope") or row.get("Scope") or "",
        "gas": row.get("gas") or row.get("Gas") or "CO2e",
        "co2e_total_ton": _float(_first_present(row, ["co2e_total_ton", "co2e_ton", "emissions_tco2e"])),
        "co2_ton": _float(_first_present(row, ["co2_ton"])),
        "ch4_ton": _float(_first_present(row, ["ch4_ton"])),
        "n2o_ton": _float(_first_present(row, ["n2o_ton"])),
        "hfc_ton": _float(_first_present(row, ["hfc_ton"])),
        "activity_value": _float(_first_present(row, ["activity_value"])),
        "activity_unit": row.get("activity_unit"),
        "methodology": row.get("methodology") or row.get("protocol") or "GPC/IPCC inventory",
        "data_quality": row.get("data_quality") or row.get("quality") or "reported",
        "source": row.get("source") or row.get("Source"),
        "citation": row.get("citation") or row.get("Citation"),
        "source_url": row.get("source_url") or row.get("url"),
        "raw_payload": raw_payload,
    }


def _float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(str(value).replace(",", ""))


def _first_present(row: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def _int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(float(str(value).replace(",", "")))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="CSV or JSON file containing official city GHG inventory rows")
    parser.add_argument("--init-only", action="store_true")
    parser.add_argument("--fetch-data-portal", action="store_true", help="Fetch official Data Portal for Cities inventory rows for configured cities")
    parser.add_argument("--fetch-climate-trace", action="store_true", help="Fetch Climate TRACE city/FUA modelled GHG rows for configured cities")
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--limit", type=int, help="Limit number of configured cities to probe")
    parser.add_argument("--cities", help="Comma-separated configured city names to fetch")
    args = parser.parse_args()

    ensure_schema()
    if args.init_only:
        print("city_ghg_inventory schema ready")
        return
    if args.fetch_data_portal:
        result = fetch_data_portal_for_configured_cities(limit=args.limit)
        print(json.dumps(result, indent=2))
        return
    if args.fetch_climate_trace:
        city_names = [city.strip() for city in args.cities.split(",") if city.strip()] if args.cities else None
        result = fetch_climate_trace_for_configured_cities(
            start_year=args.start_year,
            end_year=args.end_year,
            limit=args.limit,
            city_names=city_names,
        )
        print(json.dumps(result, indent=2))
        return
    if not args.file:
        raise SystemExit("Pass --file official_inventory.csv/json or --init-only")
    if args.file.lower().endswith(".json"):
        count = ingest_json(args.file)
    else:
        count = ingest_csv(args.file)
    print(f"Inserted city GHG inventory rows: {count}")


if __name__ == "__main__":
    main()
