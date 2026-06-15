# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  utils/satellite_fetcher.py
#
# NASA FIRMS API — Real-time Fire & Thermal Anomaly Detection
# ─────────────────────────────────────────────────────────────────────────────

import requests
import os
import pandas as pd
from io import StringIO
from datetime import datetime
from config.settings import NASA_FIRMS_KEY
from utils.helpers import get_logger

logger = get_logger("SatelliteFetcher")

class SatelliteFetcher:
    """
    Interface for NASA FIRMS (Fire Information for Resource Management System)
    to detect real-time fire clusters around cities.
    """
    
    BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or NASA_FIRMS_KEY
        if not self.api_key:
            logger.warning("NASA_FIRMS_KEY missing in .env. Satellite data will be simulated.")

    def get_fire_clusters(self, lat: float, lon: float, radius_km: int = 150):
        """
        Calculates a bounding box around the coordinates and fetches fire points.
        Returns the count and intensity of fire hotspots.
        """
        if not self.api_key:
            return self._mock_fire_data(lat, lon)

        # 1. Calculate Bounding Box (Rough approximation: 1 degree approx 111km)
        offset = radius_km / 111.0
        west, south = lon - offset, lat - offset
        east, north = lon + offset, lat + offset
        
        area_str = f"{west:.2f},{south:.2f},{east:.2f},{north:.2f}"
        
        # 2. Construct NASA FIRMS API URL
        # We use VIIRS_SNPP_NRT (S-NPP satellite, Near Real Time data)
        source = "VIIRS_SNPP_NRT"
        url = f"{self.BASE_URL}/{self.api_key}/{source}/{area_str}/1"
        
        try:
            logger.info(f"Fetching Satellite Fire Data for area: {area_str}")
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                df = pd.read_csv(StringIO(response.text))
                
                if df.empty:
                    return {"fire_count": 0, "max_brightness": 0, "satellite_source": source}
                
                # Filter by confidence (VIIRS uses 'low', 'nominal', 'high')
                significant_fires = df[df['confidence'].isin(['n', 'h'])] # Nominal/High
                
                return {
                    "fire_count": len(significant_fires),
                    "max_brightness": round(df['bright_ti4'].max(), 1),
                    "satellite_source": source,
                    "update_time": datetime.now().strftime("%Y-%m-%d %H:%M")
                }
            else:
                logger.error(f"NASA FIRMS API Error: {response.status_code}")
                return self._mock_fire_data(lat, lon)
                
        except Exception as e:
            logger.error(f"Satellite fetch error: {e}")
            return self._mock_fire_data(lat, lon)

    def _mock_fire_data(self, lat: float, lon: float):
        """Fallback with zero fires if API key missing or fails."""
        return {
            "fire_count": 0, 
            "max_brightness": 0, 
            "satellite_source": "offline-fallback",
            "mock": True
        }

if __name__ == "__main__":
    # Test for Delhi coordinates
    sf = SatelliteFetcher()
    data = sf.get_fire_clusters(28.61, 77.21)
    print(f"Fire Data: {data}")
