# -----------------------------------------------------------------------------
# MAICRAS-India | openweather_air_ingestor.py
#
# Fetches OpenWeather current air pollution data into air_history using the
# Open-Meteo-style pollutant schema used by MAICRAS.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from config.settings import OPENWEATHER_API_KEY
from utils.helpers import calculate_aqi, get_logger


logger = get_logger("OpenWeatherAirIngestor")

DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
BASE_URL = "https://api.openweathermap.org/data/2.5/air_pollution"
HISTORY_URL = "https://api.openweathermap.org/data/2.5/air_pollution/history"

COMPONENT_MAP = {
    "pm2_5": ("pm2_5", "ug/m3"),
    "pm10": ("pm10", "ug/m3"),
    "no2": ("nitrogen_dioxide", "ug/m3"),
    "so2": ("sulphur_dioxide", "ug/m3"),
    "o3": ("ozone", "ug/m3"),
    "co": ("carbon_monoxide", "ug/m3"),
    "nh3": ("ammonia", "ug/m3"),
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


def fetch_current(lat: float, lon: float) -> dict | None:
    if not OPENWEATHER_API_KEY:
        raise RuntimeError("OPENWEATHER_API_KEY is missing")

    try:
        response = requests.get(
            BASE_URL,
            params={"lat": lat, "lon": lon, "appid": OPENWEATHER_API_KEY},
            timeout=30,
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        logger.error(f"OpenWeather fetch failed: {exc}")
        return None


def fetch_history(lat: float, lon: float, start_ts: int, end_ts: int) -> dict | None:
    if not OPENWEATHER_API_KEY:
        raise RuntimeError("OPENWEATHER_API_KEY is missing")

    try:
        response = requests.get(
            HISTORY_URL,
            params={"lat": lat, "lon": lon, "start": start_ts, "end": end_ts, "appid": OPENWEATHER_API_KEY},
            timeout=45,
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        logger.error(f"OpenWeather historical fetch failed: {exc}")
        return None


def date_chunks(start: date, end: date, days: int):
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=days - 1), end)
        yield current, chunk_end
        current = chunk_end + timedelta(days=1)


def rows_from_item(city: str, state: str, item: dict, station: str) -> list[tuple]:
    ts = datetime.fromtimestamp(item.get("dt", int(time.time())), timezone.utc).replace(microsecond=0).isoformat()
    components = item.get("components", {})
    rows = []
    pollutants = {}

    for component_key, (pollutant_id, unit) in COMPONENT_MAP.items():
        value = components.get(component_key)
        if value is None:
            continue
        value = float(value)
        pollutants[pollutant_id] = value
        rows.append((city, state, station, ts, pollutant_id, value, unit))

    if pollutants:
        aqi = calculate_aqi(pollutants).get("aqi")
        if aqi is not None:
            rows.append((city, state, station, ts, "composite_aqi", float(aqi), "score"))

    return rows


def rows_from_payload(city: str, state: str, payload: dict, station: str, sample_hours: int = 1) -> list[tuple]:
    items = payload.get("list", [])
    if not items:
        return []

    rows = []
    step = max(1, int(sample_hours))
    for item in items[::step]:
        rows.extend(rows_from_item(city, state, item, station))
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


def ingest_city(city: str, dry_run: bool = False) -> int:
    meta = CITIES[city]
    payload = fetch_current(meta["lat"], meta["lon"])
    rows = rows_from_payload(city, meta.get("state"), payload or {}, "OpenWeather_Current", sample_hours=1)
    if dry_run:
        print(f"{city}: fetch_ok={bool(payload)} rows_ready={len(rows)}")
        return 0
    saved = save_rows(rows)
    logger.info(f"{city}: saved {saved} current OpenWeather rows")
    return saved


def ingest_city_history(city: str, start: date, end: date, sample_hours: int, chunk_days: int, dry_run: bool = False) -> int:
    meta = CITIES[city]
    total = 0
    for chunk_start, chunk_end in date_chunks(start, end, chunk_days):
        start_dt = datetime.combine(chunk_start, datetime.min.time(), tzinfo=timezone.utc)
        end_dt = datetime.combine(chunk_end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc) - timedelta(seconds=1)
        payload = fetch_history(meta["lat"], meta["lon"], int(start_dt.timestamp()), int(end_dt.timestamp()))
        rows = rows_from_payload(city, meta.get("state"), payload or {}, "OpenWeather_Global", sample_hours=sample_hours)
        if dry_run:
            print(f"{city}: {chunk_start} to {chunk_end} fetch_ok={bool(payload)} rows_ready={len(rows)}")
        else:
            saved = save_rows(rows)
            total += saved
            logger.info(f"{city}: saved {saved} historical rows from {chunk_start} to {chunk_end}")
        time.sleep(0.2)
    return total


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest OpenWeather current AQ data into air_history")
    parser.add_argument("--city", default=None, help="Single city to ingest; defaults to all configured cities")
    parser.add_argument("--start", default=None, help="Start date YYYY-MM-DD for historical ingest")
    parser.add_argument("--end", default=None, help="End date YYYY-MM-DD for historical ingest")
    parser.add_argument("--sample-hours", type=int, default=12, help="Keep one row every N hourly records for historical ingest")
    parser.add_argument("--chunk-days", type=int, default=90, help="Historical API request window size in days")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and validate without writing rows")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    init_db()

    cities = [args.city] if args.city else list(CITIES.keys())
    unknown = [city for city in cities if city not in CITIES]
    if unknown:
        raise SystemExit(f"Unknown city/cities: {', '.join(unknown)}")

    start = datetime.strptime(args.start, "%Y-%m-%d").date() if args.start else None
    end = datetime.strptime(args.end, "%Y-%m-%d").date() if args.end else None
    if bool(start) != bool(end):
        raise SystemExit("Both --start and --end are required for historical ingest")

    total = 0
    for city in cities:
        if start and end:
            total += ingest_city_history(city, start, end, args.sample_hours, args.chunk_days, dry_run=args.dry_run)
        else:
            total += ingest_city(city, dry_run=args.dry_run)
        time.sleep(0.1)

    if not args.dry_run:
        print(f"OpenWeather AQ rows stored: {total}")


if __name__ == "__main__":
    main()
