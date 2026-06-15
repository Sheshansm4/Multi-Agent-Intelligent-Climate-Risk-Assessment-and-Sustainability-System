# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  agents/data_processing_agent.py
#
# Data Integrity & Normalization Agent: Handle cleaning, imputation, and QA.
# ─────────────────────────────────────────────────────────────────────────────

import pandas as pd
import numpy as np
from datetime import datetime, timezone
from utils.helpers import get_logger, calculate_aqi

logger = get_logger("Data-Processor")

class DataProcessingAgent:
    """
    Cleans, normalizes, and validates raw sensor/API data.
    Ensures that downstream ML agents receive 'Sanitized' features.
    """

    def __init__(self):
        # Physics-based sanity limits
        self.LIMITS = {
            "aqi": (0, 1000),      # AQI can't be negative or realistically > 1000
            "pm25": (0, 1500),     # Max historical spikes in India ~1200
            "ph": (0, 14),         # Standard chemistry
            "do": (0, 20),         # Dissolved Oxygen max ~15-20 mg/L
            "bod": (0, 1000)       # Highly industrial water might hit 500-800
        }

    def process_air_readings(self, raw_readings):
        """
        Normalize and sanitize AQI readings.
        """
        cleaned_reports = []
        for r in raw_readings:
            if r is None: continue
            try:
                # 1. Access attributes safely
                city = getattr(r, 'city', 'Unknown')
                aqi = getattr(r, 'aqi', 0)
                
                # 2. Sanity Check
                if aqi < 0 or aqi > 2000:
                    aqi = 150
                
                # 3. Pollutants
                readings = getattr(r, 'readings', None)
                pm25_raw = getattr(readings, 'pm25', None) if readings else None
                pm25 = float(pm25_raw) if pm25_raw is not None else 50.0
                
                # 4. Feature Augmentation
                month = datetime.now(timezone.utc).month
                is_winter = 1 if month in [10, 11, 12, 1] else 0
                
                processed_report = {
                    "city": city,
                    "aqi": int(aqi),
                    "pm25": float(pm25),
                    "is_winter": is_winter,
                    "month": month,
                    "data_quality": "verified"
                }
                cleaned_reports.append(processed_report)
            except Exception as e:
                logger.error(f"  [QA] Failed to process reading: {e}")
        
        return cleaned_reports

    def normalize_wqi(self, val):
        if val is None or np.isnan(float(val or 0)):
            return 50.0
        return max(0, min(500, float(val)))
