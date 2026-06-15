# MAICRAS-India Project Report

## 1. Project Overview
MAICRAS-India (Multi-Agent Intelligent System for Climate Risks and Sustainability Development) is an 8-agent decision intelligence framework that integrates air pollution, water quality, climate stress, socioeconomic vulnerability, and policy context to generate city-level risk insights and mitigation recommendations.

The system is designed to:
- Monitor multi-domain environmental stress in near real-time.
- Predict future risk under warming scenarios (default +2.0 C).
- Prioritize interventions with cost-impact logic.
- Produce explainable, evidence-grounded outputs for decision-makers.

---

## 2. Data Sources, Raw Outputs, and Features

### 2.1 Air Data Sources
1. CPCB CAAQMS API (primary when key exists)  
2. OpenAQ API v3 (fallback)  
3. WAQI API (fallback)  
4. OpenWeather Air Pollution API (fallback + historical ingestion)  
5. Simulated city profiles (last fallback)

**Raw output fields collected (air):**
- `pm25`, `pm10`, `no2`, `so2`, `o3`, `co`
- timestamp and source metadata
- quality flags (`good`, `estimated`, `missing`)

**Derived air features used by system:**
- Composite AQI, AQI category, dominant pollutant
- Pollutant sub-indices (CPCB breakpoint interpolation)
- Alerts by severity thresholds
- Seasonal source attribution
- Health burden proxies (excess mortality, DALY, children at risk)
- Fire-context features from satellite: `fire_count`, `max_brightness`

### 2.2 Water Data Sources
1. CPCB WQM API (when key exists)  
2. Structured extraction from CPCB/NWMP PDFs into KB (`water_history`)  
3. Simulation grounded by KB averages (if live API unavailable)  
4. Pure simulation profile fallback

**Raw output fields collected (water):**
- `do`, `bod`, `cod`, `ph`, `tds`, `turbidity`, `nitrate`, `fecal_coliforms`
- toxic metals: `chromium`, `arsenic`, `fluoride`, `lead` (when available)
- timestamp, station, source metadata

**Derived water features used by system:**
- WQI score + category
- Dominant water pollutant and alert events
- Groundwater contamination risk classes
- Water-body GHG estimates (`CH4`, `N2O`, annual CO2e)
- CPCB priority and Namami Gange status tags

### 2.3 Satellite Data Source
1. NASA FIRMS (VIIRS SNPP NRT) via area query around city coordinates

**Raw output fields:**
- fire points in bounding area
- confidence classes and brightness

**Derived features:**
- active cluster count
- maximum thermal brightness
- satellite evidence flags for air-risk interpretation

### 2.4 Knowledge and Policy Context Sources
1. SQLite knowledge base (`knowledge_base.db`) from historical ingestion  
2. Chroma vector store from CPCB/NWMP PDF chunking  
3. Rulebook (`knowledge_base/rules.py`) for advisory and compliance logic  
4. State-level socioeconomic baselines (HDI/NFHS/poverty proxies in code)

---

## 3. Feature Space Summary

### 3.1 Primary Features
- Air pollutant concentrations
- Water quality parameters
- City metadata (population, basin, source tags)
- Vulnerability indicators
- Policy context status

### 3.2 Engineered Features
- `is_winter` (binary), `month` (seasonality)
- AQI sub-indices and category
- WQI weighted sub-scores
- Composite city risk score (air, water, vulnerability, population pressure)
- Scenario multipliers (heat-stagnation-concentration effects)
- Mitigation impact deltas and investment totals

---

## 4. Preprocessing and Data Quality Pipeline

Preprocessing is handled primarily by `DataProcessingAgent` and supporting normalization logic in utility modules.

### 4.1 Air Preprocessing
- Null-safe extraction of raw report attributes.
- Range sanity checks (invalid AQI reset to baseline fallback).
- Type normalization (`int`/`float` conversion).
- Seasonal feature augmentation (`month`, `is_winter`).
- Missing-data fallback defaults when upstream source unavailable.

### 4.2 Water Preprocessing
- Null-safe normalization of WQI inputs.
- Parameter clamping and fallback behavior for missing fields.
- PDF numeric cleaning during extraction:
  - unit stripping
  - numeric token extraction
  - range collapse by averaging min/max style values
- Mapping of textual headers to canonical DB parameters.

### 4.3 Source Reliability Strategy
- Ordered fallback chains for both air and water.
- Explicit source and quality tagging in outputs.
- Simulation grounded with KB historical averages where possible.

### 4.4 Knowledge Base Preprocessing
- Historical data ingestion into relational tables (`air_history`, `water_history`).
- Timestamp parsing and pollutant pivoting for model utilities.
- PDF chunking with overlap for RAG retrieval quality.
- Metadata enrichment: source file, type, year.

---

## 5. System Architecture

The architecture follows a layered, modular, multi-agent pipeline:

1. **Data Acquisition Layer**: APIs, satellite feeds, PDFs, historical stores  
2. **Integrity Layer**: validation, standardization, imputation, feature engineering  
3. **Analytical Layer**: vulnerability, policy, scenario agents  
4. **Strategic Layer**: mitigation optimization and ROI-based strategy selection  
5. **Orchestration Layer**: cross-agent synthesis with RAG-backed evidence  
6. **Presentation Layer**: structured output JSON + dashboard

Reference diagram files:
- `artifacts/system_architecture_diagram.md`
- `artifacts/system_architecture_diagram.svg`

---

## 6. System Design (Implementation View)

### 6.1 Core Modules
- `main.py`: master runtime pipeline and result assembly
- `agents/`: domain-specialized agents
- `utils/`: AQI/WQI/risk formulas, ML helper modules, satellite integration
- `knowledge_base/`: DB engine, builder, extractor, RAG processor, query engine
- `config/`: cities metadata and runtime settings
- `dashboard.py`: UI visualization layer

### 6.2 Agent Responsibilities
1. **AQIMonitorAgent**: multi-source air fetch, AQI calculation, alerts, health impact  
2. **RiverQualityAgent**: water quality, WQI, groundwater + water GHG risk  
3. **DataProcessingAgent**: sanitation and canonical feature shaping  
4. **VulnerabilityAgent**: socioeconomic + exposure-weighted vulnerability index  
5. **PolicyAgent**: NCAP/Namami Gange contextual recommendations  
6. **ScenarioAgent**: +2.0 C forward stress projections  
7. **MitigationAgent**: intervention portfolio and cost-impact outcomes  
8. **OrchestratorAgent**: final explainable synthesis (LLM+RAG or fallback rules)

### 6.3 Data Contracts
- Per-city air report object
- Per-city water report object
- Agent-level intermediate reports
- Final fused city ranking + AI insight payload in `latest_run.json`

---

## 7. Proposed Model / Algorithmic Method

The project proposes a **hybrid model** combining:
1. **Physics-informed heuristics** (heat, stagnation, concentration effects)
2. **Rule-based policy and risk logic**
3. **Random Forest-based forecasting support module**
4. **RAG-grounded explainability for decision output**

### 7.1 AQI Model
- CPCB breakpoint interpolation per pollutant.
- Composite AQI = maximum pollutant sub-index.

### 7.2 WQI Model
- Weighted normalized parameter scoring.
- Higher WQI indicates poorer water quality state in implementation.

### 7.3 Scenario Model (Current Operational Core)
- Future AQI influenced by warming-linked stagnation and extreme-event coefficients.
- Future WQI inferred from BOD concentration scaling under temperature rise.
- Tipping flags for critical projected thresholds.

### 7.4 Mitigation Model
- Rule-driven intervention selection by risk condition.
- Pollutant reduction simulation by intervention efficiency.
- ROI utility: `(initial_risk - final_risk) / cost`.

### 7.5 RAG/XAI Model
- Retrieval from CPCB/PDF vector memory.
- Evidence-conditioned synthesis by orchestrator.
- Rule-based fallback when local LLM unavailable.

---

## 8. Detailed Project Workflow

```mermaid
flowchart TD
    A[Start Pipeline] --> B[Fetch Air Data]
    A --> C[Fetch Water Data]
    B --> D[Data Processing and Feature Engineering]
    C --> D
    D --> E[Vulnerability Assessment]
    D --> F[Policy Assessment]
    D --> G[Scenario Projection +2C]
    E --> H[Mitigation Strategy Engine]
    F --> H
    G --> H
    H --> I[Orchestrator Synthesis]
    J[Knowledge Base + RAG Evidence] --> I
    I --> K[latest_run.json]
    K --> L[Dashboard and Reports]
```

### 8.1 Runtime Sequence per City
1. Pull air and water observation snapshots.
2. Normalize and engineer seasonal context.
3. Compute current risk state (AQI, WQI, vulnerability, policy flags).
4. Project future stress under climate warming.
5. Simulate mitigation combinations and cost impact.
6. Orchestrate all outputs into a city-level explainable recommendation.
7. Store and visualize ranked results.

---

## 9. Final Outcomes and Deliverables

### 9.1 System Outputs
- City-level risk rankings and categories.
- Air and water alert counts and severities.
- Composite climate-pollution risk indicator.
- Scenario-based future risk multipliers.
- Mitigation recommendations with investment estimates.
- Cross-sector nexus statements and evidence-grounded strategic insights.

### 9.2 Generated Artifacts
- `latest_run.json` (machine-readable fused output)
- Dashboard views and visual analytics
- Architecture diagrams and mathematical documentation
- ML evaluation image (`ml_performance.png`)

### 9.3 Practical Outcome
The project produces a decision-support system that moves from raw environmental data to prioritized, explainable sustainability actions at city level, with both current-state intelligence and climate-stressed future-state projection.

---

## 10. Implementation Notes and Maturity Status

- The architecture and agentic workflow are fully implemented and operational.
- Random Forest modules exist and are trainable from KB history.
- Current production path in `main.py` primarily uses scenario heuristics; RF module is optional/adjacent and can be integrated deeper into the live flow as a next upgrade.
- The system is robust to API unavailability through layered fallbacks and KB-grounded simulation.

