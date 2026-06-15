Chapter 4
SYSTEM DESIGN AND ARCHITECTURE

This chapter describes the overall system architecture of the proposed MAICRAS-India platform, including the high-level design, detailed component design, and the orchestration strategy used to generate explainable climate risk intelligence for each target city.

## 4.1 High-Level System Architecture
The proposed system follows a multi-stage, 8-agent pipeline architecture. The pipeline accepts heterogeneous environmental data streams (air APIs, water quality records, satellite signals, and historical policy/knowledge data), processes and fuses them through domain-specific agents, and produces ranked city-level risk outputs with mitigation recommendations.

Data Sources
-> 
Ingestion Agents (Air + Water)
-> 
Data Processing Agent
-> 
Context Agents (Vulnerability + Policy)
-> 
Scenario Agent (+2.0 C)
-> 
Mitigation Agent (ROI)
-> 
Orchestrator Agent (XAI + RAG/Rule)
-> 
Dashboard + JSON Outputs

The pipeline is organized into three logical layers:

- Data and Integrity Layer: multi-source ingestion, sanitization, normalization, missing-value handling, and seasonal feature engineering.
- Intelligence Layer: vulnerability, policy, scenario projection, and mitigation optimization.
- Explainability and Delivery Layer: orchestrated insight synthesis with evidence retrieval and final publication to dashboard and machine-readable outputs.

## 4.2 Component Design

### 4.2.1 AQI Monitor Agent
The AQI Monitor Agent performs multi-source air data acquisition with ordered fallback: CPCB -> OpenAQ -> WAQI -> OpenWeather -> simulation. It parses pollutant readings (`pm25`, `pm10`, `no2`, `so2`, `o3`, `co`), computes CPCB-compliant sub-indices, derives composite AQI, identifies dominant pollutants, and emits alert events based on threshold severity tiers. It also estimates public-health burden indicators (excess mortality, DALY, children at risk) and integrates satellite fire evidence (`fire_count`, `max_brightness`) to strengthen environmental context during high-pollution episodes.

### 4.2.2 River Quality Agent
The River Quality Agent ingests water quality observations from CPCB water monitoring endpoints, knowledge-base historical records extracted from official PDFs, or simulation fallback profiles when live data is unavailable. It computes WQI from weighted parameter normalization, detects critical violations (DO crash, BOD spikes, toxic metal breaches), estimates greenhouse-gas emissions from polluted water bodies (CH4, N2O, annual CO2e), and assesses groundwater contamination risk classes (arsenic/fluoride/nitrate). It outputs a city-level water intelligence report including alerts, CPCB priority class, and Namami Gange relevance tags.

### 4.2.3 Data Processing Agent
The Data Processing Agent acts as the integrity gate for downstream reasoning. It applies sanity checks, normalizes numeric ranges, fills missing values through controlled defaults, and augments records with seasonal indicators (`month`, `is_winter`). This standardization ensures that all downstream agents consume consistent, validated feature payloads, reducing cascade errors and improving stability when source quality is heterogeneous.

### 4.2.4 Vulnerability and Policy Agents
The Vulnerability Agent computes a composite vulnerability index from socioeconomic indicators (HDI, malnutrition proxy, literacy, poverty) and environmental exposure retrieved from the knowledge base. Weighted fusion creates a normalized city risk susceptibility score. The Policy Agent maps current city risk state to policy context, including NCAP alignment, Namami Gange activity status, and municipal preparedness proxies, and generates policy response recommendations proportional to current AQI/WQI stress.

### 4.2.5 Scenario and Mitigation Agents
The Scenario Agent models forward risk under warming conditions (default +2.0 C) using a heat-stagnation-concentration principle: atmospheric stagnation and ozone activation elevate air risk while thermal and hydrological stress worsen water quality. It outputs projected AQI/WQI and tipping-point flags. The Mitigation Agent then selects intervention portfolios (for example STP upgrades, EV transition, industrial scrubbers, urban forestry), simulates expected pollutant reduction impact, and computes cost-effectiveness through ROI-style analysis.

### 4.2.6 Orchestrator Agent
The Orchestrator Agent is the collaborative reasoning hub. It fuses outputs from all specialist agents into an explainable cross-sector narrative. In LLM mode, it uses retrieval-augmented evidence from the CPCB document vector store to ground recommendations. In fallback mode, it applies deterministic rule-based synthesis for reliability when local LLM services are unavailable. The final orchestration output includes priority level, risk nexus, sectoral analysis, policy conflict notes, and master recommendations.

### 4.2.7 Output Publisher and Dashboard Integration
The output publisher serializes fused results into `latest_run.json` with city rankings, summary statistics, and AI insights. The dashboard layer consumes these artifacts for visual reporting, comparative city analysis, and operational decision support.

Chapter 5
METHODOLOGY

This chapter describes the step-by-step methodology followed to implement the MAICRAS-India multi-agent climate intelligence pipeline, including data flow, algorithmic processing, decision modes, and evaluation workflow.

## 5.1 Data Collection and Preprocessing
The methodology begins with data acquisition from multiple streams:
1. Air APIs: CPCB, OpenAQ, WAQI, OpenWeather.
2. Water sources: CPCB WQM, PDF-extracted historical records, simulation fallback.
3. Satellite stream: NASA FIRMS fire anomaly signals.
4. Knowledge resources: structured SQLite history and Chroma vector memory.

Preprocessing includes schema alignment, null-safe extraction, range checks, feature casting, seasonal augmentation, and controlled default imputation. The objective is to create source-agnostic, quality-tagged feature objects that remain robust even under partial-data conditions.

## 5.2 Feature Engineering and Risk Representation
After preprocessing, the system derives analytical features:
- AQI sub-indices and dominant pollutant.
- WQI weighted subscores and category.
- Exposure-derived vulnerability factor.
- Policy compliance and intervention context flags.
- Scenario stress multipliers under warming.
- Composite city risk fusion (air, water, vulnerability, population pressure).

These engineered features form the common representation exchanged across agents for cross-domain decision making.

## 5.3 Retrieval and Historical Context Grounding
The knowledge layer is built from:
- Relational history tables (`air_history`, `water_history`) in SQLite.
- PDF chunk embeddings in Chroma for semantic evidence retrieval.

When specialist agents need historical or policy context, they query the knowledge engine and retrieval layer to ground decisions in prior observations and official report content. This reduces hallucination risk and improves traceability of recommendations.

## 5.4 Multi-Agent Decision Flow and Two-Mode Orchestration
For each city, the pipeline runs in deterministic order:
1. Air and water reports are generated.
2. Data Processing Agent sanitizes and enriches features.
3. Vulnerability and Policy Agents add socioeconomic and governance context.
4. Scenario Agent projects future stress under +2.0 C.
5. Mitigation Agent proposes and scores interventions.
6. Orchestrator Agent synthesizes final recommendations.

The orchestration layer supports two operational modes:
- Evidence-grounded LLM mode: narrative synthesis guided by retrieved context.
- Rule-based fallback mode: deterministic explainable output when LLM path is unavailable.

## 5.5 Algorithm
The complete MAICRAS workflow is summarized below:

Algorithm: Multi-Agent Climate Risk Assessment and Sustainability Recommendation
Input: City set C, multi-source data streams S, knowledge base K
Output: Ranked city risk intelligence R with mitigation recommendations

1. Initialize all agents A = {AQI, River, DataProcessing, Vulnerability, Policy, Scenario, Mitigation, Orchestrator}
2. For each city c in C:
3.   air_report <- AQI.fetch_and_analyze(c, S_air, S_satellite)
4.   water_report <- River.fetch_and_analyze(c, S_water, K)
5.   clean_features <- DataProcessing.normalize(air_report, water_report)
6.   vuln_report <- Vulnerability.assess(c, clean_features, K)
7.   policy_report <- Policy.assess(c, clean_features)
8.   scenario_report <- Scenario.project(c, clean_features, deltaT=+2.0)
9.   mitigation_report <- Mitigation.optimize(c, clean_features, scenario_report)
10.  insight <- Orchestrator.synthesize(c, air_report, water_report, vuln_report, policy_report, scenario_report, mitigation_report, K)
11.  append fused city result to R
12. Rank R by composite risk and priority
13. Export R to `latest_run.json` and dashboard
14. End

## 5.6 Evaluation Procedure and Final Outcome
Evaluation is performed at two levels:
- Pipeline output quality: city-level completeness, alert quality, interpretability of orchestrated recommendations.
- Model and analytical quality: AQI/WQI consistency checks, scenario sanity checks, and ML utility validation through confusion matrix and classification accuracy (`utils/evaluate_ml.py`).

Recent pipeline execution summary from `latest_run.json`:
- Timestamp: 2026-04-17T08:14:22Z
- Cities processed: 20
- High-priority cities: 14

Final outcome: the methodology operationalizes an end-to-end system that converts heterogeneous environmental observations into explainable, city-specific climate risk intelligence and actionable sustainability interventions.

