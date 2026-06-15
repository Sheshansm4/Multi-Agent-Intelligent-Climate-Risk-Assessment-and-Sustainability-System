# -----------------------------------------------------------------------------
# MAICRAS-India  |  knowledge_base/kb_engine.py
#
# Knowledge Base Engine — Interface for Agents to query history & memory
# -----------------------------------------------------------------------------

import sqlite3
import os
from typing import Optional, List, Dict

from utils.helpers import AQI_POLLUTANT_ALIASES

DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

AQI_STORAGE_ALIASES = {v: k for k, v in AQI_POLLUTANT_ALIASES.items()}

class KnowledgeEngine:
    def __init__(self):
        self.db_path = DB_PATH
        if not os.path.exists(self.db_path):
            print(f"Warning: KB Database not found at {self.db_path}. Please run builder.py first.")

    def _query(self, sql: str, params: tuple = ()) -> List[tuple]:
        if not os.path.exists(self.db_path):
            return []
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            conn.close()
            return rows
        except Exception as e:
            print(f"KB Query Error: {e}")
            return []

    def get_city_air_history(self, city: str, pollutant: str = "pm25") -> Dict:
        """Get average, min, and max values for a city over the historical period."""
        pollutant = AQI_STORAGE_ALIASES.get(pollutant, pollutant)
        sql = """
            SELECT AVG(avg_value), MIN(avg_value), MAX(avg_value), COUNT(*)
            FROM air_history 
            WHERE city = ? AND pollutant_id = ?
        """
        rows = self._query(sql, (city, pollutant))
        if rows and rows[0][0] is not None:
            return {
                "avg": round(rows[0][0], 2),
                "min": round(rows[0][1], 2),
                "max": round(rows[0][2], 2),
                "samples": rows[0][3]
            }
        return {"avg": 0, "min": 0, "max": 0, "samples": 0}

    def get_city_water_history(self, city: str, parameter: str = "do") -> Dict:
        """Get historical water quality averages from PDF-extracted data."""
        sql = """
            SELECT AVG(value), MIN(value), MAX(value), COUNT(*)
            FROM water_history 
            WHERE city = ? AND parameter = ?
        """
        rows = self._query(sql, (city, parameter))
        if rows and rows[0][0] is not None:
            return {
                "avg": round(rows[0][0], 3),
                "min": round(rows[0][1], 3),
                "max": round(rows[0][2], 3),
                "samples": rows[0][3]
            }
        return {"avg": None, "min": None, "max": None, "samples": 0}

    def get_city_climate_drivers(self, city: str) -> List[Dict]:
        """Return latest stored climate driver indicators for a city."""
        sql = """
            SELECT driver, sector, value, unit, method, source, citation, timestamp
            FROM climate_driver_history
            WHERE city = ?
              AND timestamp = (
                  SELECT MAX(timestamp)
                  FROM climate_driver_history
                  WHERE city = ?
              )
            ORDER BY value DESC
        """
        rows = self._query(sql, (city, city))
        return [
            {
                "driver": row[0],
                "sector": row[1],
                "value": row[2],
                "unit": row[3],
                "method": row[4],
                "source": row[5],
                "citation": row[6],
                "timestamp": row[7],
            }
            for row in rows
        ]

    def get_vulnerability_factor(self, city: str) -> float:
        """
        Calculate an environmental vulnerability factor (0.0 to 1.0)
        based on historical PM2.5 exceedance of WHO limits (5 ug/m3).
        Formula: (avg_pm25 - 5) / 100 (capped at 1.0)
        """
        hist = self.get_city_air_history(city, "pm25")
        if not hist["avg"]:
            return 0.2 # Default moderate vulnerability if no data
        
        factor = (hist["avg"] - 5) / 100.0
        return round(min(1.0, max(0.0, factor)), 3)

    def get_seasonal_trend(self, city: str, month: int) -> Dict:
        """Query how polluted a city typically is in a specific month."""
        # Using SQLite strftime to extract month from ISO 8601 strings
        # Format: 2024-01-01T00:00:00
        sql = """
            SELECT AVG(avg_value), COUNT(*)
            FROM air_history 
            WHERE city = ? AND pollutant_id = 'pm25'
            AND strftime('%m', last_update) = ?
        """
        month_str = f"{month:02d}"
        rows = self._query(sql, (city, month_str))
        if rows and rows[0][0] is not None:
            return {
                "avg_pm25": round(rows[0][0], 1),
                "samples": rows[0][1]
            }
        return {"avg_pm25": None, "samples": 0}

    def get_knowledge_summary(self) -> str:
        """Returns a summary of what's in the Knowledge Base for the Orchestrator."""
        air_count = self._query("SELECT COUNT(*) FROM air_history")[0][0]
        cities = [r[0] for r in self._query("SELECT DISTINCT city FROM air_history")]
        
        return (f"Knowledge Base Memory: {air_count} air quality records "
                f"across {len(cities)} cities. "
                f"Data includes pollutants: PM2.5, PM10, NO2, etc.")

# Example usage
if __name__ == "__main__":
    engine = KnowledgeEngine()
    print(engine.get_knowledge_summary())
    print(f"Delhi PM2.5 History: {engine.get_city_air_history('Delhi', 'pm25')}")
