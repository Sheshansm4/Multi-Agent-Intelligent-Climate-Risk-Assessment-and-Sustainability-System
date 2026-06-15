# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  agents/scenario_agent.py
#
# Scenario Forecasting Agent: Multi-Factor Climate Projection (+2.0°C)
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
from dataclasses import dataclass
import math
from utils.helpers import get_logger

logger = get_logger("ScenarioAgent")

@dataclass
class ScenarioReport:
    city: str
    scenario_name: str
    temp_rise: float
    future_aqi: int
    future_wqi: float
    risk_multiplication_factor: float
    tipping_point_reached: bool
    description: str

class ScenarioAgent:
    """
    Predicts environmental degradation under +2.0°C warming.
    Uses 'Climate Synergy' logic rather than simple multipliers.
    """

    def predict_impact(self, city, current_aqi, current_bod, temp_rise=2.0, **kwargs):
        """
        Calculates future risks using the 'Heat-Stagnation-Concentration' model.
        
        Logic:
        1. Heat increases ground-level Ozone (O3) production (Photochemical).
        2. Warming intensifies 'Atmospheric Inversion', trapping PM2.5 longer.
        3. Low river flow in summer concentrates pollutants (higher BOD).
        """
        
        # 1. AQI Projection (Non-linear stagnation)
        # At +2C, we expect ~15% baseline increase + an 'Extreme Event' coefficient
        stagnation_coeff = 1.0 + (temp_rise * 0.08)
        extreme_event_risk = 1.15 if current_aqi > 300 else 1.05
        
        future_aqi = int(current_aqi * stagnation_coeff * extreme_event_risk)
        future_aqi = min(600, future_aqi) # Cap at hazardous max
        
        # 2. WQI Projection (Concentration effect)
        # Bacterial decomposition (BOD) rates increase with temperature (Arrhenius-like)
        concentration_coeff = 1.0 + (temp_rise * 0.12)
        future_wqi = round(current_bod * concentration_coeff * 8.5, 1) # Scaling BOD to WQI
        future_wqi = min(150, future_wqi)
        
        risk_factor = round((future_aqi / max(1, current_aqi)) * (future_wqi / max(1, current_bod * 8.5)), 2)
        
        tipping_point = True if future_aqi > 450 or future_wqi > 90 else False
        
        desc = (f"At +{temp_rise}C, {city} faces a '{'Critical' if tipping_point else 'High'}' synergy risk. "
                f"Projected AQI rise due to atmospheric stagnation and ozone precursor activation.")

        return {
            "city": city,
            "future_aqi": future_aqi,
            "future_wqi": future_wqi,
            "risk_multiplication_factor": risk_factor,
            "tipping_point_reached": tipping_point,
            "description": desc
        }
