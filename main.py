# -----------------------------------------------------------------------------
# MAICRAS-India  |  main.py
# Run ALL 8 agents together with LLM Orchestrator reasoning.
# -----------------------------------------------------------------------------

import sys, os
from datetime import datetime
sys.path.insert(0, os.path.dirname(__file__))

from agents.aqi_monitor_agent     import AQIMonitorAgent
from agents.river_quality_agent   import RiverQualityAgent
from agents.vulnerability_agent   import VulnerabilityAgent
from agents.policy_agent          import PolicyAgent
from agents.scenario_agent        import ScenarioAgent
from agents.mitigation_agent      import MitigationAgent
from agents.data_processing_agent import DataProcessingAgent
from agents.orchestrator_agent    import OrchestratorAgent
from agents.dashboard_agent_pipeline import DashboardOrchestratorAgent

from utils.helpers   import composite_city_risk, get_logger, timestamp_now
from utils.ml_forecaster import forecaster
from config.cities   import CITIES
from config.settings import (WAQI_TOKEN, OPENAQ_API_KEY, OPENWEATHER_API_KEY,
                               CPCB_AQI_KEY, CPCB_WQM_KEY, print_status)

logger = get_logger("MAICRAS-Main")

IGP_STATES = {"Delhi", "Uttar Pradesh", "Haryana", "Bihar", "Punjab", "Rajasthan"}
IGP_STAGNATION_CITIES = {
    "Delhi", "Kanpur", "Agra", "Gurugram", "Faridabad", "Loni", "Noida",
    "Greater Noida", "Ghaziabad", "Muzaffarnagar", "Sonipat", "Ballabgarh",
    "Patna", "Muzaffarpur", "Mandi Gobindgarh", "Mullanpur"
}
REALTIME_AIR_SOURCES = {"cpcb_caaqms", "openaq_cpcb", "waqi", "openweather", "open_meteo_air_quality"}
REALTIME_WATER_SOURCES = {"cpcb_wqm"}


def get_aqi_label(val):
    if val <= 100: return "Good"
    if val <= 200: return "Moderate"
    if val <= 300: return "Poor"
    if val <= 400: return "Unhealthy"
    if val <= 500: return "Severe"
    return "Hazardous"


def monsoon_seasonality_index(month: int) -> float:
    if month in [7, 8, 9]:
        return 0.72
    if month in [6, 10]:
        return 0.55
    if month in [11, 12, 1, 2]:
        return 0.22
    return 0.38

def run_combined_assessment():
    print("\n" + "="*70)
    print("  MAICRAS-India -- Multi-Agent Climate Risk Assessment System")
    print("  Full 8-Agent Pipeline with Processing & Orchestration")
    print("="*70)

    print_status()

    # -- Initialise ALL agents --------------------------------------------------
    data_processor = DataProcessingAgent()
    aqi_agent      = AQIMonitorAgent(
        cpcb_api_key=CPCB_AQI_KEY,
        openaq_api_key=OPENAQ_API_KEY,
        waqi_token=WAQI_TOKEN,
        owm_api_key=OPENWEATHER_API_KEY,
        use_simulation=False
    )
    water_agent    = RiverQualityAgent(
        cpcb_api_key=CPCB_WQM_KEY,
        use_simulation=True
    )
    vuln_agent     = VulnerabilityAgent()
    policy_agent   = PolicyAgent()
    scenario_agent = ScenarioAgent()
    mitigation_agent = MitigationAgent()
    orchestrator_agent = OrchestratorAgent(use_llm=False)

    print("\n-- Phase 1: Air Quality Scan -------------------------------------")
    air_reports   = aqi_agent.run_all_cities(delay_seconds=0)

    print("\n-- Phase 2: Water Quality Scan -----------------------------------")
    water_reports = water_agent.run_all_cities(delay_seconds=0)

    # -- Building lookup maps for easy access ----------------------------------
    air_map   = {r.city: r for r in air_reports}
    water_map = {r.city: r for r in water_reports}

    # -- Phase 3: Analysis, Forecasting & Orchestration -----------------------
    print("\n-- Phase 3: Analysis, Forecasting & Orchestration ----------------")
    results = []
    orchestrator_insights = []
    
    for city, meta in CITIES.items():
        # Get raw data
        air_r   = air_map.get(city)
        water_r = water_map.get(city)
        
        # USE DATA PROCESSING AGENT: Cleaning & Normalizing at the source
        # This is where the 8th agent "protects" the reasoning loop.
        temp_cleaned = data_processor.process_air_readings([air_r]) if air_r else []
        processed_air = temp_cleaned[0] if temp_cleaned else {"aqi": 150, "pm25": 50}
        
        aqi = processed_air["aqi"]
        wqi = data_processor.normalize_wqi(water_r.wqi if water_r else None)

        # Agent: Vulnerability
        v_report = vuln_agent.get_city_vulnerability(city)
        vuln_score = v_report.vulnerability_index

        # Agent: Policy
        p_report = policy_agent.get_city_policy_report(city, aqi, wqi)

        # Agent: Scenario Forecaster
        do_val = water_r.readings.do if water_r and water_r.readings.do else 5.0
        bod_val = water_r.readings.bod if water_r and water_r.readings.bod else 6.0
        
        s_report = scenario_agent.predict_impact(
            city=city, current_do=do_val, current_o3=40.0,
            temp_rise=2.0, current_bod=bod_val, current_aqi=aqi,
            vulnerability_index=vuln_score
        )
        ml_aqi_forecast = forecaster.predict_future_aqi(city, float(aqi), warming_delta=2.0)
        ml_wqi_forecast = forecaster.predict_future_wqi(
            city, float(wqi), warming_delta=2.0, current_do=do_val, current_bod=bod_val
        )
        geochem_proj = forecaster.predict_geochemical_release(
            city=city,
            current_arsenic=(water_r.readings.arsenic if water_r and water_r.readings else None),
            current_fluoride=(water_r.readings.fluoride if water_r and water_r.readings else None),
            years_ahead=5.0
        )

        # Agent: Mitigation
        m_report = mitigation_agent.propose_solutions(city, aqi, wqi, s_report)

        # Agent: Master Orchestrator (Reasoning over all agent outputs)
        insight = orchestrator_agent.orchestrate(
            city=city, air_report=air_r, water_report=water_r,
            vuln_report=v_report, policy_report=p_report,
            scenario_report=s_report, mitigation_report=m_report
        )
        orchestrator_insights.append(insight)

        # Composite Result for UI
        composite = composite_city_risk(aqi, wqi, vuln_score)
        
        risk_label = get_aqi_label(aqi)
        month_now = datetime.now().month

        # Advanced indicators exported for dashboard (real agent outputs where available)
        nh3_val = getattr(air_r.readings, "nh3", None) if air_r and air_r.readings else None
        pb_val = getattr(air_r.readings, "pb", None) if air_r and air_r.readings else None
        tkn_val = getattr(water_r.readings, "total_nitrogen", None) if water_r and water_r.readings else None
        cd_val = getattr(water_r.readings, "cadmium", None) if water_r and water_r.readings else None

        inversion_multiplier = 1.04 if meta["state"] in IGP_STATES else 1.00
        stagnation_coefficient = 1.0 + (2.0 * 0.08) if (city in IGP_STAGNATION_CITIES and month_now in [11, 12, 1, 2]) else 1.0
        henry_do_loss = 2.0 * 0.20  # mg/L at +2C

        results.append({
            "city": city,
            "state": meta["state"],
            "aqi": aqi,
            "wqi": wqi,
            "aqi_category": air_r.aqi_category if air_r else None,
            "wqi_category": water_r.wqi_category if water_r else None,
            "aqi_dominant_pollutant": air_r.dominant_pollutant if air_r else None,
            "wqi_primary_pollutant": water_r.primary_pollutant if water_r else None,
            "aqi_top_pollutants": (
                [k for k, _ in sorted((air_r.sub_indices or {}).items(), key=lambda x: x[1], reverse=True)[:3]]
                if air_r else []
            ),
            "wqi_top_pollutants": (
                [k for k, _ in sorted((water_r.sub_scores or {}).items(), key=lambda x: x[1], reverse=True)[:3]]
                if water_r else []
            ),
            "ml_predicted_aqi_2c": ml_aqi_forecast,
            "ml_predicted_wqi_2c": ml_wqi_forecast,
            "air_source": air_r.readings.source if air_r and air_r.readings else None,
            "water_source": water_r.readings.source if water_r and water_r.readings else None,
            "aqi_current_is_realtime": (
                (air_r.readings.source in REALTIME_AIR_SOURCES)
                if air_r and air_r.readings else False
            ),
            "wqi_current_is_realtime": (
                (water_r.readings.source in REALTIME_WATER_SOURCES)
                if water_r and water_r.readings else False
            ),
            "forecast_training_source": "historical_knowledge_base",
            "forecast_training_meta": forecaster.training_info,
            "pm25": getattr(air_r.readings, "pm25", None) if air_r and air_r.readings else None,
            "pm10": getattr(air_r.readings, "pm10", None) if air_r and air_r.readings else None,
            "no2": getattr(air_r.readings, "no2", None) if air_r and air_r.readings else None,
            "so2": getattr(air_r.readings, "so2", None) if air_r and air_r.readings else None,
            "o3": getattr(air_r.readings, "o3", None) if air_r and air_r.readings else None,
            "co": getattr(air_r.readings, "co", None) if air_r and air_r.readings else None,
            "do": getattr(water_r.readings, "do", None) if water_r and water_r.readings else None,
            "bod": getattr(water_r.readings, "bod", None) if water_r and water_r.readings else None,
            "cod": getattr(water_r.readings, "cod", None) if water_r and water_r.readings else None,
            "nitrate": getattr(water_r.readings, "nitrate", None) if water_r and water_r.readings else None,
            "fecal_coliforms": getattr(water_r.readings, "fecal_coliforms", None) if water_r and water_r.readings else None,
            "chromium": getattr(water_r.readings, "chromium", None) if water_r and water_r.readings else None,
            "arsenic": getattr(water_r.readings, "arsenic", None) if water_r and water_r.readings else None,
            "fluoride": getattr(water_r.readings, "fluoride", None) if water_r and water_r.readings else None,
            "vulnerability": vuln_score,
            "composite": composite,
            "risk_label": risk_label,
            "air_alerts": len(air_r.alerts) if air_r else 0,
            "water_alerts": len(water_r.alerts) if water_r else 0,
            "nexus": insight.primary_risk_nexus,
            "nh3": round(nh3_val, 2) if nh3_val is not None else None,
            "pb": round(pb_val, 4) if pb_val is not None else None,
            "tkn": round(tkn_val, 2) if tkn_val is not None else None,
            "cadmium": round(cd_val, 5) if cd_val is not None else None,
            "igp_inversion_multiplier": round(inversion_multiplier, 3),
            "igp_stagnation_coefficient": round(stagnation_coefficient, 3),
            "monsoon_seasonality_index": monsoon_seasonality_index(month_now),
            "henry_do_loss_mg_l": round(henry_do_loss, 2),
            "groundwater_depth_m": (
                round(water_r.groundwater.depth_to_water_m, 1)
                if water_r and water_r.groundwater and water_r.groundwater.depth_to_water_m is not None else None
            ),
            "groundwater_trend": (
                water_r.groundwater.trend
                if water_r and water_r.groundwater else None
            ),
            "treatment_gap_mld": (
                water_r.treatment_gap.get("immediate_gap_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "domestic_gap_mld": (
                water_r.treatment_gap.get("domestic_gap_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "industrial_gap_mld": (
                water_r.treatment_gap.get("industrial_gap_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "combined_treatment_gap_mld": (
                water_r.treatment_gap.get("combined_gap_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "cetp_capacity_mld": (
                water_r.treatment_gap.get("cetp_capacity_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "effective_cetp_mld": (
                water_r.treatment_gap.get("effective_cetp_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "effective_stp_mld": (
                water_r.treatment_gap.get("effective_stp_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "sewage_mld": (
                water_r.treatment_gap.get("sewage_mld")
                if water_r and water_r.treatment_gap else None
            ),
            "stp_gap_reference": (
                water_r.treatment_gap.get("reference")
                if water_r and water_r.treatment_gap else None
            ),
            "geo_arsenic_future_mg_l_5y": geochem_proj.get("arsenic_future_mg_l"),
            "geo_fluoride_future_mg_l_5y": geochem_proj.get("fluoride_future_mg_l"),
            "geo_projected_drawdown_m_5y": geochem_proj.get("projected_drawdown_m"),
            "mitigation_cost_benefit": m_report.get("cost_benefit"),
            "policy_tradeoff_matrix": p_report.policy_tradeoff_matrix,
            "policy_contradictions": p_report.policy_contradictions,
        })

    # -- Saving Output ---------------------------------------------------------
    temp_data = {
        "summary": {
            "timestamp": timestamp_now(),
            "city_count": len(results),
            "severe_count": len([r for r in results if r['aqi'] >= 400]),
            "unhealthy_count": len([r for r in results if r['aqi'] >= 300 and r['aqi'] < 400]),
            "moderate_count": len([r for r in results if r['aqi'] < 300])
        },
        "city_rankings": results,
        "ai_insights": [
            {
                "city": ins.city,
                "priority": ins.priority_level,
                "nexus": ins.primary_risk_nexus,
                "sectoral_analysis": ins.sectoral_analysis,
                "policy": ins.conflicting_policy_note,
                "recommendation": ins.master_recommendation,
                "evidence": ins.evidence_citation
            } for ins in orchestrator_insights
        ]
    }
    with open("latest_run.json", "w") as f:
        import json
        json.dump(temp_data, f, indent=4)

    # Build the dashboard-specific AQI + Weather + GHG agent artifact.
    # WQI stays in the backend data layer but is intentionally excluded from
    # visible dashboard reasoning packets for the current product scope.
    try:
        dashboard_agent = DashboardOrchestratorAgent()
        dashboard_agent.write_dashboard_ready(horizon_days=30, horizon_label="30 days")
    except Exception as exc:
        logger.warning("Dashboard-ready agent artifact generation failed: %s", exc)

    logger.info("Full 8-Agent scan complete. Data sanitized and stored.")
    return results

if __name__ == "__main__":
    run_combined_assessment()
