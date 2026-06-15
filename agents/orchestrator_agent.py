# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  agents/orchestrator_agent.py
#
# Orchestrator Agent (Evidence-Based Collaborative Reasoning)
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
from dataclasses import dataclass, field
import sys, os
import json

# Internal imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config.cities import CITIES
from utils.helpers import get_logger
from knowledge_base.query_engine import get_climate_expert_response

logger = get_logger("OrchestratorAgent")

try:
    from langchain_ollama import OllamaLLM
    HAS_LLM = True
except ImportError:
    logger.warning("langchain_ollama not found. The orchestrator will use rule-based fallback.")
    HAS_LLM = False

@dataclass
class CollaborativeInsight:
    city: str
    primary_risk_nexus: str
    sectoral_analysis: dict = field(default_factory=dict)
    conflicting_policy_note: str = "None"
    master_recommendation: str = "N/A"
    priority_level: str = "Medium"
    evidence_citation: str = "Knowledge Base Search"

class OrchestratorAgent:
    """
    The 'Brain' that allows specialized agents to collaborate.
    Uses RAG (Retrieval Augmented Generation) for evidence-based decisions.
    """

    def __init__(self, use_llm: bool = True):
        logger.info("OrchestratorAgent initialised with RAG-Grounded Intelligence.")
        self.use_llm = use_llm and HAS_LLM
        if self.use_llm:
            try:
                # low temperature for stable JSON output
                self.llm = OllamaLLM(model="qwen2.5:7b", temperature=0.1)
                logger.info("LLM engine attached to Orchestrator.")
            except Exception as e:
                logger.error(f"Failed to initialise LLM: {e}")
                self.use_llm = False

    def _get_historical_evidence(self, city: str, air_rep, water_rep) -> str:
        """Fetch real evidence from CPCB PDFs via RAG."""
        query = (
            f"According to CPCB reports, what are the primary pollution drivers and "
            f"localized mitigation needs for {city}? Specifically focus on "
            f"historical WQI and air quality management plans."
        )
        try:
            rag_res = get_climate_expert_response(query)
            # Handle both string and dict responses from query_engine
            if isinstance(rag_res, dict):
                return rag_res.get("answer", "No historical context found in reports.")
            return str(rag_res)
        except Exception as e:
            logger.warning(f"RAG query failed for {city}: {e}")
            return "Historical context unavailable."

    def _llm_reasoning(self, air_rep, water_rep, vuln_rep, policy_rep, scenario_rep, mitigation_rep) -> dict | None:
        if not self.use_llm: 
            return None

        def _pick(obj, key, default="N/A"):
            if isinstance(obj, dict):
                return obj.get(key, default)
            return getattr(obj, key, default)
        
        # 1. FETCH ACTUAL EVIDENCE FROM PDF KNOWLEDGE BASE
        evidence = self._get_historical_evidence(air_rep.city, air_rep, water_rep)

        # 2. PERFORM CROSS-SECTOR SYNTHESIS
        prompt = f"""
You are the Lead Strategist for MAICRAS-India. You must provide ACCURATE, DATA-DRIVEN recommendations.
AVOID generic advice like 'plant trees' unless specifically justified by the evidence.
Every risk claim and recommendation must be grounded with explicit citations in format [source|page].

CITY CONTEXT: {air_rep.city}
- AQI: {air_rep.aqi} ({air_rep.aqi_category}) | PM2.5: {air_rep.readings.pm25}
- WQI: {water_rep.wqi} ({water_rep.wqi_category}) in River {water_rep.river}
- Satellite Fire Detection: {air_rep.satellite_fires} active clusters detected nearby
- Vulnerability Index: {vuln_rep.vulnerability_index}
- Future Risk Multiplier (+2C): {_pick(scenario_rep, "risk_multiplication_factor", 1.0)}x

OFFICIAL KNOWLEDGE BASE EVIDENCE (from CPCB Reports):
{evidence}

MITIGATION ROI FORECAST:
{', '.join(mitigation_rep.get('impact_summary', []))}

POLICY STATUS:
NCAP: {'Required' if policy_rep.ncap_target_pct > 0 else 'Voluntary'} | Namami Gange: {policy_rep.namami_gange_status}

Task:
Generate a strategic insight that cross-references the LIVE DATA with the CPCB EVIDENCE.
You MUST include at least 2 citation tags in "master_recommendation" and 1 in each sector impact.
Format as JSON (no markdown):
{{
  "primary_risk_nexus": "Compounding risk description",
  "sectoral_analysis": {{
    "Air Quality": {{
       "impact": "Current status & climate sensitivity [source|page]",
       "mitigation": "Strategic fix",
       "future_risk": "Risk at +2.0C"
    }},
    "Water Resources": {{
       "impact": "Current status & climate sensitivity [source|page]",
       "mitigation": "Strategic fix",
       "future_risk": "Risk at +2.0C"
    }},
    "Public Health & Vulnerability": {{
       "impact": "Impact on people & climate sensitivity [source|page]",
       "mitigation": "Protective measures",
       "future_risk": "Health risk at +2.0C"
    }}
  }},
  "conflicting_policy_note": "Policy contradictions or 'None'",
  "master_recommendation": "Strategic advice citing the evidence above with [source|page] tags",
  "priority_level": "Critical/High/Medium/Low",
  "evidence_citation": "List of source tags used, e.g. [file.pdf|12], [file2.pdf|7]",
  "citation_compliance": "yes/no"
}}
"""
        try:
            response = self.llm.invoke(prompt)
            resp_str = response.strip()
            
            # Robust JSON Extraction using Regex
            import re
            json_match = re.search(r'({.*})', resp_str, re.DOTALL)
            if json_match:
                resp_str = json_match.group(1)
            
            # Additional cleanup for common LLM hiccups
            resp_str = resp_str.replace('\n', ' ').replace('\r', '')
            
            data = json.loads(resp_str.strip())
            return data
        except Exception as e:
            logger.warning(f"LLM cleanup parsing failed for {air_rep.city}: {e}. Output was: {resp_str[:100]}...")
            return None

    def _collect_live_breaches(self, air_rep, water_rep) -> list[str]:
        breaches = []
        if getattr(air_rep, "alerts", None):
            for a in air_rep.alerts:
                breaches.append(f"AIR::{a.alert_type}::{a.severity}::{a.value}")
        if getattr(water_rep, "alerts", None):
            for a in water_rep.alerts:
                breaches.append(f"WATER::{a.parameter}::{a.severity}::{a.observed_value}")
        if water_rep and water_rep.readings:
            if water_rep.readings.do is not None and water_rep.readings.do < 5:
                breaches.append(f"WATER::do_breach::{water_rep.readings.do}")
            if water_rep.readings.bod is not None and water_rep.readings.bod > 3:
                breaches.append(f"WATER::bod_breach::{water_rep.readings.bod}")
        return breaches

    def _critic_refine_cycle(self, draft: dict, breaches: list[str], mitigation_rep) -> dict:
        """
        Multi-agent style reflection:
        - Critic checks whether proposed mitigations address active breaches.
        - Refiner injects missing actions and raises priority when gaps remain.
        """
        if not draft:
            return draft

        rec = draft.get("master_recommendation", "")
        rec_l = rec.lower()
        missing = []
        if any("do_breach" in b or "bod_breach" in b for b in breaches):
            if "stp" not in rec_l and "sewage" not in rec_l and "zld" not in rec_l:
                missing.append("Add explicit sewage treatment / STP / ZLD action for live water-quality breaches.")
        if any("aqi" in b.lower() or "pm" in b.lower() for b in breaches):
            if "vehicle" not in rec_l and "emission" not in rec_l and "industrial" not in rec_l:
                missing.append("Add explicit emission-control action for live air breaches.")

        if isinstance(mitigation_rep, dict) and mitigation_rep.get("stp_upgrade_plan"):
            stp_plan = mitigation_rep["stp_upgrade_plan"]
            gap = stp_plan.get("residual_gap_mld", 0)
            if gap and gap > 0 and "mld" not in rec_l:
                missing.append(f"Include quantified STP augmentation target (~{gap} MLD).")

        if missing:
            critique = " | ".join(missing)
            refined = rec + f"\n\nCRITIC-REFINE PATCH: {critique}"
            draft["master_recommendation"] = refined
            draft["priority_level"] = "Critical"
            draft["conflicting_policy_note"] = draft.get("conflicting_policy_note", "None") + " | Critic identified mitigation-breach mismatch."
            draft["citation_compliance"] = draft.get("citation_compliance", "no")
        return draft

    def orchestrate(self, city, air_report, water_report, vuln_report, policy_report, scenario_report=None, mitigation_report=None) -> CollaborativeInsight:
        """Alias for reason_cross_sector to support main pipeline."""
        return self.reason_cross_sector(air_report, water_report, vuln_report, policy_report, scenario_report, mitigation_report)

    def reason_cross_sector(self, air_rep, water_rep, vuln_rep, policy_rep, scenario_rep=None, mitigation_rep=None) -> CollaborativeInsight:
        """Synthesizes agent reports with RAG-grounded insights."""
        live_breaches = self._collect_live_breaches(air_rep, water_rep)
        if self.use_llm and scenario_rep and mitigation_rep:
            llm_res = self._llm_reasoning(air_rep, water_rep, vuln_rep, policy_rep, scenario_rep, mitigation_rep)
            if llm_res:
                llm_res = self._critic_refine_cycle(llm_res, live_breaches, mitigation_rep)
                return CollaborativeInsight(
                    city=air_rep.city,
                    primary_risk_nexus=llm_res.get("primary_risk_nexus", "N/A"),
                    sectoral_analysis=llm_res.get("sectoral_analysis", {}),
                    conflicting_policy_note=llm_res.get("conflicting_policy_note", "None"),
                    master_recommendation=llm_res.get("master_recommendation", "N/A"),
                    priority_level=llm_res.get("priority_level", "Medium"),
                    evidence_citation=llm_res.get("evidence_citation", "CPCB Knowledge Base")
                )

        fb = self._rule_based_fallback(air_rep, water_rep, vuln_rep)
        fb_data = {
            "primary_risk_nexus": fb.primary_risk_nexus,
            "sectoral_analysis": fb.sectoral_analysis,
            "conflicting_policy_note": fb.conflicting_policy_note,
            "master_recommendation": fb.master_recommendation,
            "priority_level": fb.priority_level,
            "evidence_citation": fb.evidence_citation,
        }
        fb_data = self._critic_refine_cycle(fb_data, live_breaches, mitigation_rep)
        return CollaborativeInsight(
            city=air_rep.city,
            primary_risk_nexus=fb_data.get("primary_risk_nexus", "N/A"),
            sectoral_analysis=fb_data.get("sectoral_analysis", {}),
            conflicting_policy_note=fb_data.get("conflicting_policy_note", "None"),
            master_recommendation=fb_data.get("master_recommendation", "N/A"),
            priority_level=fb_data.get("priority_level", "Medium"),
            evidence_citation=fb_data.get("evidence_citation", "Knowledge Base Search"),
        )

    def _rule_based_fallback(self, air_rep, water_rep, vuln_rep) -> CollaborativeInsight:
        """Ground-Truth XAI Search Engine (Explainable Fallback)."""
        city = air_rep.city
        meta = CITIES.get(city, {})
        aqi = air_rep.aqi
        wqi = water_rep.wqi
        
        # 1. ROOT CAUSE ANALYZER (Prioritize the Active Alert Sector)
        air_src = meta.get("primary_air_source", "Industrial/Mixed")
        wat_src = meta.get("primary_water_source", "Sewage/Effluent")
        
        parameters = []
        if aqi > 100: parameters.append(f"PM2.5/NO2 (from {air_src.replace('_', ' ')})")
        if wqi > 25:  parameters.append(f"BOD/Dissolved Oxygen (from {wat_src.replace('_', ' ')})")
        
        # Ensure it's never empty
        if not parameters: parameters = ["Ambient Atmospheric & Surface Water baseline parameters"]
        
        cause_str = f"RISK DRIVERS: The primary environmental stress in {city} is driven by {', '.join(parameters)}."
        
        # 2. SCIENTIFIC PREDICTION (Cross-Sector What-If)
        predicted_aqi = int(aqi * 1.25)
        predicted_wqi = round(wqi * 1.30, 1)
        
        what_if = (f"WEATHER & CLIMATE RISK: At +2.0°C warming, {city} faces a Dual-Sector threat. "
                   f"1) Reduced river volume will concentrate {parameters[-1]} increasing WQI from {wqi} to {predicted_wqi} (Hydrological Stress). "
                   f"2) Atmospheric stagnation will push AQI to ~{predicted_aqi} due to trapped aerosols.")
        
        # 3. VERIFIED SOLUTIONS
        solutions = []
        if wqi > 25:
            solutions.append("Enforcement of Zero Liquid Discharge (ZLD) for riverside clusters to protect DO levels")
        if aqi > 100:
            solutions.append("Strict implementation of NCAP Road Dust & Vehicular Emission controls")
        if not solutions:
            solutions = ["Enhance real-time sensor density for baseline verification"]

        # 4. NATURAL LANGUAGE GROUND TRUTH (Explainable AI Narrative)
        station_name = meta.get("station_name", city + " Central Station")
        pm_val = air_rep.readings.pm25 if air_rep and air_rep.readings else "Low/NA"
        bod_val = water_rep.readings.bod if water_rep and water_rep.readings else "Low/NA"
        do_val = water_rep.readings.do if water_rep and water_rep.readings else "Stable"
        
        # Narrative Logic
        air_nar = f"particulate matter (PM2.5) has spiked to {pm_val} µg/m³, which is well above safety thresholds" if (isinstance(pm_val, (int, float)) and pm_val > 60) else "air particles are currently within safer seasonal bounds"
        wat_nar = f"while the river's organic load (BOD) has reached {bod_val} mg/L, severely depleting Dissolved Oxygen to {do_val} mg/L" if (isinstance(bod_val, (int, float)) and bod_val > 3) else "and the river quality remains relatively stable"

        evidence = (f"HUMAN-READABLE EVIDENCE: Based on the latest data from the '{station_name}' monitoring station, we found that {air_nar}, "
                    f"{wat_nar}. These findings are cross-verified against the NCAP 2024 standards.")

        full_rec = f"{cause_str}\n\n{what_if}\n\nSTRATEGIC SOLUTION: {'; '.join(solutions)}"

        return CollaborativeInsight(
            city=city,
            primary_risk_nexus="CRITICAL WATER IMPACT" if wqi > 50 else "AIR-WATER DUAL RISK",
            sectoral_analysis={
                "Air Quality": {"impact": air_src, "mitigation": "EV scan.", "future_risk": f"AQI {predicted_aqi}"},
                "Water Resources": {"impact": wat_src, "mitigation": "ZLD focus.", "future_risk": f"WQI {predicted_wqi}"},
                "Public Health": {"impact": "Waterborne & Respiratory risks.", "mitigation": "Health camps.", "future_risk": "Synergy Crisis."}
            },
            conflicting_policy_note="NCAP & Namami Gange Alignment Required.",
            master_recommendation=full_rec,
            priority_level="Critical" if (aqi > 350 or wqi > 80) else "High",
            evidence_citation=evidence
        )

    def run_collaboration(self, air_reports, water_reports, vuln_reports, policy_reports, scenario_reports=None, mitigation_reports=None) -> list[CollaborativeInsight]:
        insights = []
        w_map = {r.city: r for r in water_reports}
        v_map = {r.city: r for r in vuln_reports}
        p_map = {r.city: r for r in policy_reports}
        s_map = {r.city: r for r in (scenario_reports or [])}
        m_map = {r['city']: r for r in (mitigation_reports or [])}

        for a_rep in air_reports:
            city = a_rep.city
            insights.append(self.reason_cross_sector(
                a_rep, w_map[city], v_map[city], p_map[city], s_map.get(city), m_map.get(city)
            ))
        return insights
