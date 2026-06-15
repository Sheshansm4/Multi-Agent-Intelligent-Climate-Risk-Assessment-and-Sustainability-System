from __future__ import annotations

from dataclasses import dataclass
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.cities import CITIES
from utils.helpers import get_logger

logger = get_logger("MitigationAgent")


@dataclass
class MitigationProject:
    name: str
    category: str
    est_cost_cr: float
    target_pollutant: str
    reduction_efficiency: float
    guideline_ref: str


class MitigationAgent:
    STRATEGIES = {
        "STP_Upgrade": MitigationProject(
            "Advanced Sewage Treatment (STP)",
            "Water",
            50.0,
            "bod",
            0.65,
            "CPCB National Inventory of STPs 2021 + NCAP fund convergence guidance",
        ),
        "EV_Bus_Fleet": MitigationProject(
            "Electric Bus Transition", "Air", 120.0, "pm25", 0.25,
            "NCAP city action templates for transport emissions",
        ),
        "Urban_Forestry": MitigationProject(
            "Miyawaki Urban Forests", "Nature", 15.0, "pm10", 0.40,
            "NCAP urban greening co-benefit line-items",
        ),
        "Industrial_Scrubbers": MitigationProject(
            "Industrial Emission Scrubbers", "Air", 85.0, "so2", 0.80,
            "CPCB compliance directives for high-polluting sectors",
        ),
    }

    STP_COST_PER_MLD_CR = 2.35  # planning heuristic for tertiary STP upgrades
    STP_OPEX_PER_MLD_CR_PER_YEAR = 0.14
    CETP_COST_PER_MLD_CR = 3.10
    CETP_OPEX_PER_MLD_CR_PER_YEAR = 0.20

    def _budgeted_stp_upgrade(self, city: str, wqi: float) -> dict:
        meta = CITIES.get(city, {})
        sewage = float(meta.get("sewage_mld", 0.0))
        capacity = float(meta.get("stp_capacity_mld", 0.0))
        planned = float(meta.get("planned_stp_mld", 0.0))
        immediate_gap = max(0.0, sewage - capacity)
        residual_gap = max(0.0, sewage - (capacity + planned))

        urgency_factor = 1.0
        if wqi > 80:
            urgency_factor = 1.30
        elif wqi > 50:
            urgency_factor = 1.15

        capex_needed = round(residual_gap * self.STP_COST_PER_MLD_CR * urgency_factor, 2)
        return {
            "city": city,
            "sewage_mld": sewage,
            "installed_stp_mld": capacity,
            "planned_stp_mld": planned,
            "immediate_gap_mld": round(immediate_gap, 2),
            "residual_gap_mld": round(residual_gap, 2),
            "recommended_new_stp_mld": round(residual_gap, 2),
            "estimated_capex_cr": capex_needed,
            "funding_guideline": "NCAP convergence + state AMRUT/JJM sewerage financing guidance",
            "source_citation": meta.get("citation", "CPCB STP + CGWB baseline"),
        }

    def propose_solutions(self, city, aqi, wqi, scenario_report):
        selected = []
        if aqi > 200:
            selected.append("EV_Bus_Fleet")
        if aqi > 400:
            selected.append("Industrial_Scrubbers")
        if wqi > 50:
            selected.append("STP_Upgrade")
        if aqi > 100:
            selected.append("Urban_Forestry")
        if not selected:
            selected = ["Urban_Forestry"]

        initial_metrics = {"aqi": aqi, "wqi": wqi}
        outcome = self.apply_mitigation(city, initial_metrics, selected)
        outcome["stp_upgrade_plan"] = self._budgeted_stp_upgrade(city, wqi)
        outcome["cost_benefit"] = self._build_cost_benefit(city, aqi, wqi, selected, outcome["stp_upgrade_plan"])
        outcome["policy_guidance"] = [
            "NCAP funds prioritize air quality measures; water projects should use converged urban-mission financing.",
            "Use CPCB/NMCG telemetry to phase STP retrofits in high-gap drains first.",
        ]
        return outcome

    def _build_cost_benefit(self, city: str, aqi: float, wqi: float, selected: list[str], stp_plan: dict) -> dict:
        meta = CITIES.get(city, {})
        sewage_mld = float(meta.get("sewage_mld", 0.0))
        industrial_effluent_mld = float(meta.get("industrial_effluent_mld", sewage_mld * 0.22))
        residual_gap = float(stp_plan.get("residual_gap_mld", 0.0))

        strategy_capex = sum(self.STRATEGIES[s].est_cost_cr for s in selected if s in self.STRATEGIES)
        stp_capex = float(stp_plan.get("estimated_capex_cr", 0.0))
        cetp_gap_mld = max(0.0, industrial_effluent_mld - float(meta.get("cetp_capacity_mld", industrial_effluent_mld * 0.65)))
        cetp_capex = round(cetp_gap_mld * self.CETP_COST_PER_MLD_CR, 2)
        total_capex = round(strategy_capex + stp_capex + cetp_capex, 2)

        total_opex_annual = round(
            (residual_gap * self.STP_OPEX_PER_MLD_CR_PER_YEAR) +
            (cetp_gap_mld * self.CETP_OPEX_PER_MLD_CR_PER_YEAR), 2
        )

        projected_pm25_reduction = max(0.1, (aqi * 0.18))
        projected_wqi_reduction = max(0.1, (wqi * 0.12))
        treated_volume_mld = max(0.1, residual_gap + cetp_gap_mld)

        return {
            "total_capex_cr": total_capex,
            "total_opex_annual_cr": total_opex_annual,
            "roi_indicators": {
                "cost_per_ugm3_pm25_removed_cr": round(total_capex / projected_pm25_reduction, 4),
                "cost_per_wqi_point_improvement_cr": round(total_capex / projected_wqi_reduction, 4),
                "cost_per_mld_gap_closed_cr": round(total_capex / treated_volume_mld, 4),
                "opex_per_mld_per_year_cr": round(total_opex_annual / treated_volume_mld, 4),
            },
            "assumptions": {
                "pm25_reduction_fraction": 0.18,
                "wqi_improvement_fraction": 0.12,
                "stp_opex_cr_per_mld_year": self.STP_OPEX_PER_MLD_CR_PER_YEAR,
                "cetp_opex_cr_per_mld_year": self.CETP_OPEX_PER_MLD_CR_PER_YEAR,
            },
        }

    def apply_mitigation(self, city, initial_metrics, selected_strategies):
        new_metrics = initial_metrics.copy()
        total_cost = 0.0
        impact_summary = []
        references = []

        for key in selected_strategies:
            strat = self.STRATEGIES.get(key)
            if not strat:
                continue
            total_cost += strat.est_cost_cr
            if strat.target_pollutant in new_metrics and new_metrics[strat.target_pollutant] is not None:
                old_val = new_metrics[strat.target_pollutant]
                reduction = old_val * strat.reduction_efficiency
                new_metrics[strat.target_pollutant] = max(0.0, old_val - reduction)
                impact_summary.append(f"{strat.name}: -{reduction:.1f} {strat.target_pollutant}")
            references.append(strat.guideline_ref)

        return {
            "new_metrics": new_metrics,
            "total_investment_cr": round(total_cost, 2),
            "impact_summary": impact_summary,
            "guideline_citations": sorted(list(set(references))),
            "confidence_score": 0.88,
        }

    def calculate_roi(self, initial_risk, final_risk, cost_cr):
        if cost_cr == 0:
            return 0.0
        return round((initial_risk - final_risk) / cost_cr, 4)
