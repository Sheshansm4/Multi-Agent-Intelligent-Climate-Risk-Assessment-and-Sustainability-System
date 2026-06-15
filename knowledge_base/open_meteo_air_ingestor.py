# -----------------------------------------------------------------------------
# MAICRAS-India | open_meteo_air_ingestor.py
#
# Fetches Open-Meteo Air Quality current/historical data into air_history.
# Open-Meteo does not require an API key.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from typing import Iterable

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import calculate_aqi, get_logger


logger = get_logger("OpenMeteoAirIngestor")

DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
HOURLY_FIELDS = [
    "pm2_5",
    "pm10",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "carbon_monoxide",
    "ammonia",
]
FIELD_MAP = {
    "pm2_5": ("pm2_5", "ug/m3"),
    "pm10": ("pm10", "ug/m3"),
    "nitrogen_dioxide": ("nitrogen_dioxide", "ug/m3"),
    "sulphur_dioxide": ("sulphur_dioxide", "ug/m3"),
    "ozone": ("ozone", "ug/m3"),
    "carbon_monoxide": ("carbon_monoxide", "ug/m3"),
    "ammonia": ("ammonia", "ug/m3"),
}


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS air_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT,
                state TEXT,
                station TEXT,
                last_update TEXT,
                pollutant_id TEXT,
                min_value REAL,
                max_value REAL,
                avg_value REAL,
                unit TEXT,
                UNIQUE(city, station, last_update, pollutant_id)
            )
            """
        )


def date_chunks(start: date, end: date, days: int) -> Iterable[tuple[date, date]]:
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=days - 1), end)
        yield current, chunk_end
        current = chunk_end + timedelta(days=1)


def fetch_open_meteo(lat: float, lon: float, start: date | None = None, end: date | None = None) -> dict | None:
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(HOURLY_FIELDS),
        "timezone": "auto",
    }
    if start and end:
        params["start_date"] = start.isoformat()
        params["end_date"] = end.isoformat()

    try:
        response = requests.get(BASE_URL, params=params, timeout=45)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        logger.error(f"Open-Meteo fetch failed: {exc}")
        return None


def _value(field: str, raw_value) -> float | None:
    if raw_value is None:
        return None
    return float(raw_value)


def _current_index(times: list[str]) -> int:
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


def rows_from_payload(
    city: str,
    state: str,
    payload: dict,
    sample_hours: int,
    current_only: bool = False,
) -> list[tuple]:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return []

    rows: list[tuple] = []
    step = max(1, int(sample_hours))
    indexes = [_current_index(times)] if current_only else range(0, len(times), step)
    for idx in indexes:
        ts = times[idx]
        pollutants: dict[str, float] = {}
        for field, (pollutant_id, unit) in FIELD_MAP.items():
            arr = hourly.get(field, [])
            if idx >= len(arr):
                continue
            value = _value(field, arr[idx])
            if value is None:
                continue
            pollutants[pollutant_id] = value
            rows.append((city, state, "OpenMeteo_AirQuality", ts, pollutant_id, value, unit))

        if pollutants:
            aqi_result = calculate_aqi(pollutants)
            rows.append(
                (
                    city,
                    state,
                    "OpenMeteo_AirQuality",
                    ts,
                    "composite_aqi",
                    float(aqi_result.get("aqi") or 0),
                    "score",
                )
            )

    return rows


def save_rows(rows: list[tuple]) -> int:
    if not rows:
        return 0
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.executemany(
            """
            INSERT OR REPLACE INTO air_history
            (city, state, station, last_update, pollutant_id, avg_value, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        return cur.rowcount


def ingest_city(city: str, start: date | None, end: date | None, sample_hours: int, chunk_days: int) -> int:
    meta = CITIES[city]
    state = meta.get("state")
    total = 0

    if start and end:
        for chunk_start, chunk_end in date_chunks(start, end, chunk_days):
            payload = fetch_open_meteo(meta["lat"], meta["lon"], chunk_start, chunk_end)
            saved = save_rows(rows_from_payload(city, state, payload or {}, sample_hours))
            total += saved
            logger.info(f"{city}: saved {saved} rows from {chunk_start} to {chunk_end}")
            time.sleep(0.2)
    else:
        payload = fetch_open_meteo(meta["lat"], meta["lon"])
        saved = save_rows(rows_from_payload(city, state, payload or {}, sample_hours, current_only=True))
        total += saved
        logger.info(f"{city}: saved {saved} current/forecast rows")

    return total


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest Open-Meteo AQ data into air_history")
    parser.add_argument("--city", default=None, help="Single city to ingest; defaults to all configured cities")
    parser.add_argument("--start", default=None, help="Start date YYYY-MM-DD for historical ingest")
    parser.add_argument("--end", default=None, help="End date YYYY-MM-DD for historical ingest")
    parser.add_argument("--sample-hours", type=int, default=12, help="Keep one row every N hourly records")
    parser.add_argument("--chunk-days", type=int, default=31, help="API request window size in days")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and validate API payloads without writing rows")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    init_db()

    start = datetime.strptime(args.start, "%Y-%m-%d").date() if args.start else None
    end = datetime.strptime(args.end, "%Y-%m-%d").date() if args.end else None
    if bool(start) != bool(end):
        raise SystemExit("Both --start and --end are required for historical ingest")

    cities = [args.city] if args.city else list(CITIES.keys())
    unknown = [city for city in cities if city not in CITIES]
    if unknown:
        raise SystemExit(f"Unknown city/cities: {', '.join(unknown)}")

    total = 0
    for city in cities:
        if args.dry_run:
            meta = CITIES[city]
            payload = fetch_open_meteo(meta["lat"], meta["lon"], start, end)
            rows = rows_from_payload(city, meta.get("state"), payload or {}, args.sample_hours, current_only=not (start and end))
            print(f"{city}: fetch_ok={bool(payload)} rows_ready={len(rows)}")
        else:
            total += ingest_city(city, start, end, args.sample_hours, args.chunk_days)

    if not args.dry_run:
        print(f"Open-Meteo AQ rows stored: {total}")


if __name__ == "__main__":
    main()
