# -----------------------------------------------------------------------------
# MAICRAS-India | water_pdf_ingestor.py
#
# Extracts real CPCB/NWMP water-quality rows from local PDFs into an auditable
# table. It intentionally avoids loose river/state proxy matching so extracted
# rows are not mislabeled as city-specific observations.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pdfplumber

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import get_logger


logger = get_logger("WaterPDFIngestor")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

PDF_PREFIXES = (
    "WQuality_River-Data",
    "Water_Quality_data_of_Med_Min_River",
    "NWMP_DATA",
    "Water_Quality_Canals",
    "Water_Quality_Drains_STPs__WTPs",
    "Water_pond_tanks",
)

PARAMETER_ALIASES = {
    "temperature": ("temperature", "temp"),
    "do": ("dissolved oxygen", "dissolved o2", "oxygen", " do "),
    "ph": ("ph", "p h"),
    "conductivity": ("conductivity", "umho", "mho", "ľmho", "μmho"),
    "bod": ("bod", "b o d"),
    "nitrate": ("nitrate", "nitrite"),
    "fecal_coliforms": ("fecal coliform", "faecal coliform"),
    "total_coliforms": ("total coliform",),
    "tds": ("total dissolved solids", "tds"),
    "fluoride": ("fluoride",),
    "arsenic": ("arsenic",),
    "fecal_streptococci": ("fecal streptococci", "faecal streptococci"),
}

PARAMETER_UNITS = {
    "temperature": "degC",
    "do": "mg/L",
    "ph": "unit",
    "conductivity": "umhos/cm",
    "bod": "mg/L",
    "nitrate": "mg/L",
    "fecal_coliforms": "MPN/100ml",
    "total_coliforms": "MPN/100ml",
    "tds": "mg/L",
    "fluoride": "mg/L",
    "arsenic": "mg/L",
    "fecal_streptococci": "MPN/100ml",
}

VALID_RANGES = {
    "temperature": (0.0, 45.0),
    "do": (0.0, 20.0),
    "ph": (0.0, 14.0),
    "conductivity": (0.0, 100000.0),
    "bod": (0.0, 500.0),
    "nitrate": (0.0, 200.0),
    "fecal_coliforms": (0.0, 10000000.0),
    "total_coliforms": (0.0, 10000000.0),
    "tds": (0.0, 10000.0),
    "fluoride": (0.0, 20.0),
    "arsenic": (0.0, 5.0),
    "fecal_streptococci": (0.0, 10000000.0),
}

CITY_ALIASES = {
    "Visakhapatnam": ["visakhapatnam", "vishakhapatnam", "vizag"],
    "Vasco da Gama": ["vasco da gama", "vasco"],
    "Hubballi": ["hubballi", "hubli"],
    "Bengaluru": ["bengaluru", "bangalore"],
    "Mysuru": ["mysuru", "mysore"],
    # Keep only aliases for configured CITIES keys. Prayagraj/Allahabad exists
    # in legacy synthetic data but is not a configured dashboard city.
    "Panaji": ["panaji", "panjim"],
}


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS water_pdf_observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            state TEXT,
            river TEXT,
            station_code TEXT,
            monitoring_location TEXT,
            source_pdf TEXT NOT NULL,
            source_page INTEGER,
            observation_year INTEGER,
            observation_date TEXT,
            parameter TEXT NOT NULL,
            min_value REAL,
            max_value REAL,
            value REAL NOT NULL,
            unit TEXT,
            validation_status TEXT NOT NULL,
            match_method TEXT NOT NULL,
            data_quality TEXT NOT NULL,
            citation TEXT,
            raw_row TEXT,
            retrieved_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(city, source_pdf, source_page, station_code, observation_year, parameter)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_water_pdf_city_year ON water_pdf_observations(city, observation_year)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_water_pdf_param ON water_pdf_observations(parameter)")


def extract_from_pdfs(pdf_paths: list[Path], strict_city_only: bool = True) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for pdf_path in pdf_paths:
        year = _year_from_name(pdf_path.name)
        logger.info("Scanning %s", pdf_path.name)
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_idx, page in enumerate(pdf.pages, 1):
                    for table in page.extract_tables() or []:
                        rows.extend(_extract_table_rows(table, pdf_path.name, page_idx, year, strict_city_only))
        except Exception as exc:
            logger.warning("Failed to scan %s: %s", pdf_path.name, exc)
    return rows


def ingest_rows(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    fields = [
        "city",
        "state",
        "river",
        "station_code",
        "monitoring_location",
        "source_pdf",
        "source_page",
        "observation_year",
        "observation_date",
        "parameter",
        "min_value",
        "max_value",
        "value",
        "unit",
        "validation_status",
        "match_method",
        "data_quality",
        "citation",
        "raw_row",
    ]
    with sqlite3.connect(DB_PATH) as conn:
        ensure_schema(conn)
        conn.executemany(
            f"""
            INSERT OR REPLACE INTO water_pdf_observations
            ({", ".join(fields)})
            VALUES ({", ".join("?" for _ in fields)})
            """,
            [tuple(row.get(field) for field in fields) for row in rows],
        )
        conn.commit()
        return int(conn.total_changes)


def _extract_table_rows(
    table: list[list[Any]],
    source_pdf: str,
    page_idx: int,
    year: int | None,
    strict_city_only: bool,
) -> list[dict[str, Any]]:
    if not table:
        return []
    out: list[dict[str, Any]] = []
    for row_idx, row in enumerate(table):
        if not row or len(row) < 8:
            continue
        station_code = _station_code(row)
        if not station_code:
            continue
        location_idx = _location_index(row)
        if location_idx is None:
            continue
        monitoring_location = _clean_text(row[location_idx])
        state = _find_state(row)
        city, match_method = _match_city(monitoring_location, state)
        if not city and strict_city_only:
            continue
        if not city:
            continue

        param_columns = _infer_parameter_columns(table, row_idx, location_idx)
        for parameter, (min_idx, max_idx) in param_columns.items():
            min_value = _numeric_value(row[min_idx]) if min_idx < len(row) else None
            max_value = _numeric_value(row[max_idx]) if max_idx is not None and max_idx < len(row) else None
            if min_value is None and max_value is None:
                continue
            values = [v for v in [min_value, max_value] if v is not None]
            value = round(sum(values) / len(values), 6)
            validation_status = _validate(parameter, value, min_value, max_value)
            if validation_status != "valid":
                continue
            out.append(
                {
                    "city": city,
                    "state": CITIES[city].get("state"),
                    "river": CITIES[city].get("river"),
                    "station_code": station_code,
                    "monitoring_location": monitoring_location,
                    "source_pdf": source_pdf,
                    "source_page": page_idx,
                    "observation_year": year,
                    "observation_date": f"{year}-06-01" if year else None,
                    "parameter": parameter,
                    "min_value": min_value,
                    "max_value": max_value,
                    "value": value,
                    "unit": PARAMETER_UNITS.get(parameter),
                    "validation_status": validation_status,
                    "match_method": match_method,
                    "data_quality": "official_pdf_annual_min_max_average",
                    "citation": f"CPCB/NWMP water quality PDF: {source_pdf}, page {page_idx}",
                    "raw_row": json.dumps(row, ensure_ascii=True),
                }
            )
    return out


def _infer_parameter_columns(table: list[list[Any]], row_idx: int, location_idx: int) -> dict[str, tuple[int, int | None]]:
    header_rows = table[max(0, row_idx - 5) : row_idx]
    cols = max(len(row) for row in table[max(0, row_idx - 5) : row_idx + 1] if row)
    header_text_by_col = []
    for col in range(cols):
        text = " ".join(_clean_text(r[col]) for r in header_rows if col < len(r) and r[col])
        header_text_by_col.append(_norm(text))

    mappings: dict[str, tuple[int, int | None]] = {}
    for col, text in enumerate(header_text_by_col):
        parameter = _parameter_from_header(text)
        if not parameter:
            continue
        min_idx = col
        max_idx = col + 1 if col + 1 < cols else None
        if max_idx is not None:
            next_text = header_text_by_col[max_idx]
            next_parameter = _parameter_from_header(next_text)
            if next_parameter and next_parameter != parameter:
                max_idx = None
        mappings.setdefault(parameter, (min_idx, max_idx))

    # If header inference fails for common compact 2024 layouts.
    if not mappings and location_idx in {1, 2}:
        offset = 3 if _looks_like_state_column(table[row_idx], 2) else 4
        common = ["temperature", "do", "ph", "conductivity", "bod", "nitrate", "fecal_coliforms", "total_coliforms"]
        for i, parameter in enumerate(common):
            min_idx = offset + (i * 2)
            mappings[parameter] = (min_idx, min_idx + 1)
    return mappings


def _parameter_from_header(text: str) -> str | None:
    padded = f" {text} "
    for parameter, aliases in PARAMETER_ALIASES.items():
        if any(alias in padded for alias in aliases):
            return parameter
    return None


def _match_city(location: str, state: str) -> tuple[str | None, str | None]:
    loc = _norm(location)
    state_norm = _norm(state)
    candidates: dict[str, list[str]] = {city: [_norm(city)] for city in CITIES}
    for city, aliases in CITY_ALIASES.items():
        candidates.setdefault(city, [_norm(city)]).extend(aliases)

    for city, aliases in candidates.items():
        expected_state = _norm(CITIES[city].get("state"))
        if state_norm and expected_state and expected_state not in state_norm:
            continue
        for alias in aliases:
            if not alias:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", loc):
                return city, "strict_city_name_in_monitoring_location"
    return None, None


def _station_code(row: list[Any]) -> str | None:
    for cell in row[:2]:
        text = _clean_text(cell)
        if re.fullmatch(r"\d{2,6}", text):
            return text
    return None


def _location_index(row: list[Any]) -> int | None:
    # Usually station code is col 0 and monitoring location col 1.
    if len(row) > 1 and _clean_text(row[1]) and not re.fullmatch(r"\d{2,6}", _clean_text(row[1])):
        return 1
    if len(row) > 2 and _clean_text(row[2]):
        return 2
    return None


def _find_state(row: list[Any]) -> str:
    states = {_norm(meta.get("state")): meta.get("state") for meta in CITIES.values()}
    for cell in row[:6]:
        text = _norm(cell)
        for state_norm, state in states.items():
            if state_norm and state_norm in text:
                return state
    return ""


def _looks_like_state_column(row: list[Any], idx: int) -> bool:
    if idx >= len(row):
        return False
    text = _norm(row[idx])
    return any(_norm(meta.get("state")) in text for meta in CITIES.values())


def _numeric_value(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).replace(",", "")
    matches = re.findall(r"(?<![A-Za-z])-?\d+(?:\.\d+)?", text)
    if not matches:
        return None
    nums = [float(match) for match in matches]
    return round(sum(nums) / len(nums), 6)


def _validate(parameter: str, value: float, min_value: float | None, max_value: float | None) -> str:
    lo, hi = VALID_RANGES.get(parameter, (0.0, float("inf")))
    values = [v for v in [value, min_value, max_value] if v is not None]
    if any(v < lo or v > hi for v in values):
        return "invalid_range"
    if min_value is not None and max_value is not None and min_value > max_value:
        return "invalid_min_gt_max"
    return "valid"


def _year_from_name(name: str) -> int | None:
    match = re.search(r"20\d{2}", name)
    return int(match.group(0)) if match else None


def _clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _norm(value: Any) -> str:
    text = _clean_text(value).lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _pdf_paths() -> list[Path]:
    return [
        path
        for path in sorted(Path(".").glob("*.pdf"))
        if path.name.startswith(PDF_PREFIXES)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit-files", type=int)
    args = parser.parse_args()

    pdfs = _pdf_paths()
    if args.limit_files:
        pdfs = pdfs[: args.limit_files]
    rows = extract_from_pdfs(pdfs)
    summary = {
        "pdfs_scanned": len(pdfs),
        "rows_extracted": len(rows),
        "cities": len({row["city"] for row in rows}),
        "city_list": sorted({row["city"] for row in rows}),
    }
    print(json.dumps(summary, indent=2))
    if not args.dry_run:
        inserted = ingest_rows(rows)
        print(json.dumps({"inserted_or_replaced": inserted}, indent=2))


if __name__ == "__main__":
    main()
