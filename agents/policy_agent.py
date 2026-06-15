# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  agents/policy_agent.py
#
# Policy Agent
# ------------
# Responsibilities:
#   1. Track compliance with National Clean Air Programme (NCAP) targets.
#   2. Monitor Namami Gange / River Cleaning project status.
#   3. Evaluate local municipal governance on sustainability.
#   4. Recommend policy interventions based on current risk levels.
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
from dataclasses import dataclass, field
import sys, os

# Internal imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config.cities import CITIES
from utils.helpers import get_logger

logger = get_logger("PolicyAgent")

@dataclass
class PolicyReport:
    city: str
    ncap_target_pct: float     # % reduction target by 2026
    ncap_compliance: bool      # Is the city on track?
    namami_gange_status: str   # active | pending | none
    municipal_swm_score: int   # 1-10 (Solid Waste Management)
    policy_recommendations: list[str] = field(default_factory=list)
    policy_tradeoff_matrix: dict = field(default_factory=dict)
    policy_contradictions: list[str] = field(default_factory=list)

class PolicyAgent:
    """
    Agent responsible for policy analysis and compliance tracking.
    """

    def __init__(self):
        logger.info("PolicyAgent initialised")

    def _build_tradeoff_matrix(self, current_aqi: int, current_wqi: float) -> dict:
        actions = {
            "industrial_scrubbers": {"economy": -2, "decarbonization": 4, "water_conservation": 1},
            "ev_bus_transition": {"economy": -1, "decarbonization": 5, "water_conservation": 0},
            "stp_upgrade": {"economy": -2, "decarbonization": 1, "water_conservation": 5},
            "groundwater_recharge": {"economy": -1, "decarbonization": 1, "water_conservation": 4},
            "cooling_demand_growth": {"economy": 2, "decarbonization": -3, "water_conservation": -1},
        }

        contradictions = []
        for action, score in actions.items():
            if score["economy"] >= 1 and (score["decarbonization"] <= -2 or score["water_conservation"] <= -2):
                contradictions.append(
                    f"{action} improves economy but materially harms climate/water objectives"
                )
            if score["decarbonization"] >= 4 and score["water_conservation"] <= -1:
                contradictions.append(
                    f"{action} decarbonizes but increases water stress"
                )

        priority_actions = []
        if current_aqi > 200:
            priority_actions.extend(["industrial_scrubbers", "ev_bus_transition"])
        if current_wqi > 60:
            priority_actions.extend(["stp_upgrade", "groundwater_recharge"])
        if not priority_actions:
            priority_actions = ["groundwater_recharge"]

        return {
            "criteria": ["economy", "decarbonization", "water_conservation"],
            "actions": actions,
            "priority_actions": list(dict.fromkeys(priority_actions)),
            "contradictions": contradictions,
        }

    def get_city_policy_report(self, city: str, current_aqi: int, current_wqi: float) -> PolicyReport:
        if city not in CITIES:
            raise ValueError(f"City '{city}' not found.")

        city_meta = CITIES[city]
        
        # NCAP logic
        is_ncap = city_meta.get("ncap_city", False)
        target = 30.0 if is_ncap else 0.0
        # If AQI > 200, compliance is likely failing or urgent
        compliance = True if current_aqi < 150 else False
        
        # Namami Gange (Ganga basin rivers)
        basin = city_meta.get("river_basin", "")
        ng_status = "active" if basin == "Ganga" else "none"
        if city in ("Delhi", "Agra", "Kanpur", "Patna"): ng_status = "critical_active"

        # Municipal scores (Simulated based on city size)
        pop = city_meta.get("population", 500000)
        swm_score = 7 if pop < 1000000 else 4  # Larger cities often struggle more

        recs = []
        if current_aqi > 300:
            recs.append("Activate GRAP Stage IV (Emergency measures)")
            recs.append("Immediate halt on all construction activities")
        elif current_aqi > 200:
            recs.append("Increase frequency of road sweeping and water sprinkling")
        
        if current_wqi > 70:
            recs.append("Strict enforcement of industrial effluent standards (STPs)")
            recs.append("Upgrade municipal sewage treatment capacity")
        
        if ng_status != "none" and current_wqi > 60:
            recs.append("Review Namami Gange project phase execution in this stretch")

        tradeoff = self._build_tradeoff_matrix(current_aqi, current_wqi)
        if tradeoff["contradictions"]:
            recs.append("Resolve policy trade-off contradictions before budget locking")

        report = PolicyReport(
            city=city,
            ncap_target_pct=target,
            ncap_compliance=compliance,
            namami_gange_status=ng_status,
            municipal_swm_score=swm_score,
            policy_recommendations=recs,
            policy_tradeoff_matrix=tradeoff,
            policy_contradictions=tradeoff["contradictions"],
        )
        return report

    def run_all_cities(self, city_data_map: dict) -> list[PolicyReport]:
        """
        Expects city_data_map = { 'Delhi': {'aqi': 250, 'wqi': 65}, ... }
        """
        reports = []
        for city in CITIES.keys():
            data = city_data_map.get(city, {'aqi': 150, 'wqi': 50})
            reports.append(self.get_city_policy_report(city, data['aqi'], data['wqi']))
        return reports

if __name__ == "__main__":
    agent = PolicyAgent()
    # Dummy data
    data_map = {"Delhi": {"aqi": 350, "wqi": 80}, "Kanpur": {"aqi": 210, "wqi": 75}}
    for city, data in data_map.items():
        report = agent.get_city_policy_report(city, data['aqi'], data['wqi'])
        print(f"\nPolicy Report for {city}:")
        print(f"  NCAP Target: {report.ncap_target_pct}%")
        print(f"  Recommendations: {', '.join(report.policy_recommendations)}")
