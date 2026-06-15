# -----------------------------------------------------------------------------
# MAICRAS-India  |  knowledge_base/builder.py
#
# Knowledge Base Builder -- Populates SQLite with 1 year of historical data
# Uses Data.gov.in (OGD) API for AQI and Water Quality
# -----------------------------------------------------------------------------

import sqlite3
import requests
import time
from datetime import datetime, timedelta
import sys, os

# Add project root to sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.settings import DATAGOV_API_KEY as API_KEY, OPENWEATHER_API_KEY
from config.cities import CITIES
from utils.helpers import get_logger, calculate_aqi

logger = get_logger("KB-Builder")

DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

# -- OpenWeather Historical Ingestion ------------------------------------------

def fetch_owm_history(lat, lon, start_ts, end_ts):
    """Fetch historical air pollution from OpenWeather."""
    url = "http://api.openweathermap.org/data/2.5/air_pollution/history"
    params = {
        "lat": lat, "lon": lon,
        "start": start_ts, "end": end_ts,
        "appid": OPENWEATHER_API_KEY
    }
    try:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"  OWM Error: {e}")
        return None

def ingest_3yr_aqi():
    """Fetch 3 years of historical AQI for all 20 cities and save to DB."""
    if not OPENWEATHER_API_KEY:
        logger.error("No OpenWeather API Key found. Skipping historical fetch.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Define 3-year range
    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=3 * 365)
    
    print(f"\n🚀 Fetching 3 Years of AQI History ({start_dt.date()} to {end_dt.date()})")
    
    for city, meta in CITIES.items():
        print(f"  -> Processing {city}...")
        
        # Fetch in 3-month chunks
        current_start = start_dt
        while current_start < end_dt:
            current_end = min(current_start + timedelta(days=90), end_dt)
            start_ts = int(current_start.timestamp())
            end_ts = int(current_end.timestamp())
            
            data = fetch_owm_history(meta['lat'], meta['lon'], start_ts, end_ts)
            
            if data and 'list' in data:
                count = 0
                # Sample every 12 hours (noon and midnight)
                for entry in data['list'][::12]:
                    ts = datetime.fromtimestamp(entry['dt']).isoformat()
                    comps = entry.get('components', {})
                    
                    pollutants = {
                        "pm2_5": comps.get("pm2_5"),
                        "pm10": comps.get("pm10"),
                        "nitrogen_dioxide": comps.get("no2"),
                        "sulphur_dioxide": comps.get("so2"),
                        "ozone": comps.get("o3"),
                        "carbon_monoxide": comps.get("co"),
                        "ammonia": comps.get("nh3"),
                    }
                    aqi_res = calculate_aqi(pollutants)
                    aqi_val = aqi_res.get("aqi", 0)

                    for p_id, val in pollutants.items():
                        if val is None:
                            continue
                        cursor.execute('''
                            INSERT OR IGNORE INTO air_history 
                            (city, state, station, last_update, pollutant_id, avg_value, unit)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (city, meta['state'], "OpenWeather_Global", ts, p_id, val, "ug/m3"))
                    
                    cursor.execute('''
                        INSERT OR IGNORE INTO air_history 
                        (city, state, station, last_update, pollutant_id, avg_value, unit)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (city, meta['state'], "OpenWeather_Global", ts, "composite_aqi", aqi_val, "score"))
                    count += 1
                
                conn.commit()
                print(f"     [OK] {city}: Saved {count} snapshots ({current_start.date()})")
            
            current_start = current_end
            time.sleep(0.5)

    conn.close()

# Data.gov.in Resource IDs
# Real-time AQI (History is available by offset/limit)
AQI_RESOURCE_ID = "3b013951-8307-4e4a-813d-ebc30358f798"
# Note: Water quality resource IDs can vary by year; we'll start with AQI
WATER_RESOURCE_ID = "9d21e1db-c90b-4491-80f4-beecf9e4d693" 

def init_db():
    """Initialise the SQLite knowledge base schema."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Air Quality History
    cursor.execute('''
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
    ''')

    # Water Quality History
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS water_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            river TEXT,
            station TEXT,
            timestamp TEXT,
            parameter TEXT,
            value REAL,
            unit TEXT,
            UNIQUE(city, station, timestamp, parameter)
        )
    ''')
    
    # Metadata / Policy Knowledge
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS city_metadata (
            city TEXT PRIMARY KEY,
            ncap_status INTEGER,
            population INTEGER,
            vulnerability_score REAL
        )
    ''', )

    conn.commit()
    conn.close()
    logger.info(f"Database initialised at {DB_PATH}")

def fetch_aqi_history(limit=1000, offset=0):
    """
    Fetch AQI data from Data.gov.in. 
    To get 1 year of data, we need to iterate through offsets.
    """
    if not API_KEY:
        logger.error("No Data.gov.in API Key found in .env")
        return None

    url = f"https://api.data.gov.in/resource/{AQI_RESOURCE_ID}"
    params = {
        "api-key": API_KEY,
        "format": "json",
        "limit": limit,
        "offset": offset
    }

    try:
        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error fetching AQI data: {e}")
        return None

def save_air_data(records):
    """Save API records to SQLite."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    count = 0
    for r in records:
        try:
            # Data.gov.in fields for AQI resource
            cursor.execute('''
                INSERT OR IGNORE INTO air_history 
                (city, state, station, last_update, pollutant_id, min_value, max_value, avg_value, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                r.get('city'), 
                r.get('state'), 
                r.get('station'), 
                r.get('last_update'), 
                r.get('pollutant_id'),
                r.get('pollutant_min'),
                r.get('pollutant_max'),
                r.get('pollutant_avg'),
                r.get('pollutant_unit')
            ))
            if cursor.rowcount > 0:
                count += 1
        except Exception as e:
            continue
            
    conn.commit()
    conn.close()
    return count

def build_knowledge_base():
    """Main loop to populate historical data."""
    init_db()
    
    print("\n" + "═"*70)
    print("  BUILDING MAICRAS KNOWLEDGE BASE (Memory Layer)")
    print("  Sources: OpenWeather (3yr Air) & Data.gov.in (WQM)")
    print("═"*70)

    # 1. Fetch 3 years of Air Quality from OpenWeather
    ingest_3yr_aqi()
    
    # 2. Fetch WQM / AQI from Data.gov.in (Existing logic)
    total_saved = 0
    batch_size = 1000
    
    for i in range(5): # Fetch 5 batches
        offset = i * batch_size
        print(f"  -> Fetching batch {i+1} (Offset: {offset})...")
        
        data = fetch_aqi_history(limit=batch_size, offset=offset)
        if data and 'records' in data:
            saved = save_air_data(data['records'])
            total_saved += saved
            print(f"     ✓ Saved {saved} new records.")
        else:
            print("     ✗ No data or error.")
            break
            
        time.sleep(1) # Be nice to the API

    print("\n" + "═"*70)
    print(f"  SUCCESS: Knowledge Base Built with {total_saved} air quality records.")
    print(f"  Location: {DB_PATH}")
    print("═"*70 + "\n")

if __name__ == "__main__":
    # Ensure DATAGOV_API_KEY is in settings before running
    build_knowledge_base()
