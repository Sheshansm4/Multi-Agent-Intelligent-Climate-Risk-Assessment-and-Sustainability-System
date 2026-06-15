# -----------------------------------------------------------------------------
# MAICRAS-India | open_meteo_weather_ingestor.py
#
# Fetches Open-Meteo weather history/current forecast into weather_history.
# Open-Meteo weather APIs do not require an API key.
# -----------------------------------------------------------------------------

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import get_logger


logger = get_logger("OpenMeteoWeatherIngestor")

DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "precipitation",
    "rain",
    "pressure_msl",
    "cloud_cover",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
]


def ensure_schema() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                state TEXT,
                source TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                variable_id TEXT NOT NULL,
                value REAL,
                unit TEXT,
                UNIQUE(city, source, timestamp, variable_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_weather_city_time ON weather_history(city, timestamp)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_weather_var ON weather_history(variable_id)")


def fetch_weather(city: str, start: date | None, end: date | None, mode: str, retries: int = 5, backoff_seconds: int = 60) -> dict[str, Any]:
    meta = CITIES[city]
    endpoint = ARCHIVE_URL if mode == "history" else FORECAST_URL
    params: dict[str, Any] = {
        "latitude": meta["lat"],
        "longitude": meta["lon"],
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": "auto",
    }
    if mode == "history":
        params["start_date"] = start.isoformat()
        params["end_date"] = end.isoformat()
    else:
        params["past_days"] = 1
        params["forecast_days"] = 16

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = requests.get(endpoint, params=params, timeout=45)
            if response.status_code == 429:
                wait = backoff_seconds * (attempt + 1)
                logger.warning("[%s] Open-Meteo rate limited; waiting %ss before retry %s/%s", city, wait, attempt + 1, retries)
                time.sleep(wait)
                continue
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
            if attempt >= retries:
                break
            wait = min(backoff_seconds * (attempt + 1), 300)
            logger.warning("[%s] fetch retry %s/%s after error: %s", city, attempt + 1, retries, exc)
            time.sleep(wait)
    raise last_error or RuntimeError("Open-Meteo request failed")


def parse_rows(city: str, payload: dict[str, Any], source: str, sample_hours: int = 1) -> list[tuple]:
    meta = CITIES[city]
    hourly = payload.get("hourly", {})
    units = payload.get("hourly_units", {})
    times = hourly.get("time", [])
    rows: list[tuple] = []

    for idx, ts in enumerate(times):
        if sample_hours > 1 and idx % sample_hours != 0:
            continue
        for variable in HOURLY_VARIABLES:
            values = hourly.get(variable, [])
            if idx >= len(values):
                continue
            value = values[idx]
            if value is None:
                continue
            rows.append(
                (
                    city,
                    meta.get("state"),
                    source,
                    ts,
                    variable,
                    float(value),
                    units.get(variable),
                )
            )
    return rows


def store_rows(rows: list[tuple]) -> int:
    if not rows:
        return 0
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO weather_history
            (city, state, source, timestamp, variable_id, value, unit)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        return conn.total_changes


def daterange_chunks(start: date, end: date, chunk_days: int) -> list[tuple[date, date]]:
    chunks = []
    cur = start
    while cur <= end:
        chunk_end = min(end, cur + timedelta(days=chunk_days - 1))
        chunks.append((cur, chunk_end))
        cur = chunk_end + timedelta(days=1)
    return chunks


def city_has_full_history(city: str, start: date, end: date) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT COUNT(DISTINCT substr(timestamp, 1, 10)), COUNT(DISTINCT variable_id),
                   MIN(timestamp), MAX(timestamp)
            FROM weather_history
            WHERE city = ? AND source = 'OpenMeteo_Weather_History'
            """,
            (city,),
        ).fetchone()
    if not row:
        return False
    days, variables, min_ts, max_ts = row
    expected_days = (end - start).days + 1
    return bool(days >= expected_days and variables >= len(HOURLY_VARIABLES) and str(min_ts).startswith(start.isoformat()) and str(max_ts)[:10] >= end.isoformat())


def ingest_city(city: str, start: date | None, end: date | None, mode: str, sample_hours: int, chunk_days: int, dry_run: bool, pause_seconds: float) -> int:
    total = 0
    source = "OpenMeteo_Weather_History" if mode == "history" else "OpenMeteo_Weather_CurrentForecast"
    chunks = [(start, end)] if mode != "history" else daterange_chunks(start, end, chunk_days)

    for chunk_start, chunk_end in chunks:
        payload = fetch_weather(city, chunk_start, chunk_end, mode)
        rows = parse_rows(city, payload, source, sample_hours=sample_hours)
        logger.info(
            "[%s] %s %s..%s rows_ready=%s",
            city,
            mode,
            chunk_start,
            chunk_end,
            len(rows),
        )
        if not dry_run:
            total += store_rows(rows)
        else:
            total += len(rows)
        time.sleep(pause_seconds)
    return total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", help="Specific city; defaults to all configured cities")
    parser.add_argument("--mode", choices=["history", "current"], default="history")
    parser.add_argument("--start", default="2020-01-01")
    parser.add_argument("--end", default=datetime.now(timezone.utc).date().isoformat())
    parser.add_argument("--sample-hours", type=int, default=6, help="Store every Nth hourly row for history")
    parser.add_argument("--chunk-days", type=int, default=90)
    parser.add_argument("--pause-seconds", type=float, default=2.0, help="Pause between API requests")
    parser.add_argument("--resume-missing", action="store_true", help="Skip cities that already have complete history for the requested date range")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ensure_schema()
    cities = [args.city] if args.city else list(CITIES.keys())
    start = datetime.fromisoformat(args.start).date()
    end = datetime.fromisoformat(args.end).date()

    grand_total = 0
    for city in cities:
        if city not in CITIES:
            logger.warning("Skipping unknown city: %s", city)
            continue
        hours = 1 if args.mode == "current" else max(1, args.sample_hours)
        try:
            if args.mode == "history" and args.resume_missing and city_has_full_history(city, start, end):
                logger.info("[%s] history already complete; skipping", city)
                continue
            grand_total += ingest_city(city, start, end, args.mode, hours, args.chunk_days, args.dry_run, args.pause_seconds)
        except Exception as exc:
            logger.error("[%s] weather ingest failed: %s", city, exc)

    logger.info("Weather ingest complete rows=%s dry_run=%s", grand_total, args.dry_run)


if __name__ == "__main__":
    main()
