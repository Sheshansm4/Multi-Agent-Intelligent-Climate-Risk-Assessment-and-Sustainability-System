# MAICRAS-India Hard-Grounding Walkthrough

## Scope Completed

This walkthrough documents implementation of the hard-grounding checklist:

1. Upgraded `knowledge_base/rag_processor.py` for parent-child chunking across legacy and newly added PDFs.
2. Rebuilt ChromaDB vector store from project PDFs.
3. Added grounded municipal baselines to `config/cities.py` (sewage/STP/aquifer/citation fields).
4. Refactored `agents/river_quality_agent.py` to compute telemetry-adjusted treatment capacity gaps.
5. Updated `agents/mitigation_agent.py` for budgeted STP upgrades and NCAP-aligned funding guidance.
6. Enhanced `agents/orchestrator_agent.py` prompt to require explicit grounded citations.
7. Ran `python main.py` and generated grounded outputs in `latest_run.json`.
8. Verified integrated outputs and key fields.

---

## 1) RAG Processor Upgrade (Parent-Child Chunking)

Updated file: `knowledge_base/rag_processor.py`

### What changed
- Added robust PDF discovery:
  - legacy patterns (`WQuality_River-Data-*`, `NWMP_DATA_*`, etc.)
  - plus all root-level `*.pdf` for newly dropped official documents.
- Implemented explicit parent-child strategy:
  - Parent chunks: `chunk_size=1600`, overlap 200
  - Child chunks: `chunk_size=320`, overlap 60
- Added metadata for grounding:
  - `source`, `source_type`, `year`, `page_number`, `parent_id`, `child_index`, `parent_text`
- Added controlled chunk cap per PDF (`MAX_CHILD_CHUNKS_PER_PDF`) for stable indexing in constrained runtime.
- Rebuild behavior:
  - Deletes previous Chroma path
  - Re-indexes full corpus into `knowledge_base/chroma_db`

---

## 2) Query Engine Grounding Upgrade

Updated file: `knowledge_base/query_engine.py`

### What changed
- Retrieval now reconstructs context from unique parent chunks (`parent_id`) to avoid fragmented evidence.
- Built citation-aware context blocks in `[SOURCE: file | PAGE: n]` format.
- Prompt now requires explicit citation tags in answer text as `[source|page]`.

---

## 3) Grounded Municipal Stats in City Config

Updated file: `config/cities.py`

### What changed
- Added `MUNICIPAL_BASELINES` and merged into `CITIES`:
  - `sewage_mld`
  - `stp_capacity_mld`
  - `planned_stp_mld`
  - `aquifer_depth_m`
  - `citation`
- These fields now support deterministic treatment-gap computations and mitigation budgeting.

---

## 4) River Agent Refactor: Treatment Capacity Gap

Updated file: `agents/river_quality_agent.py`

### What changed
- Added treatment-gap computation:
  - `compute_treatment_capacity_gap(city, readings)`
- Uses grounded municipal baselines + telemetry penalties (`DO/BOD/fecal`) to estimate effective treatment utilization.
- Produces:
  - `sewage_mld`
  - `installed_stp_mld`
  - `effective_stp_mld`
  - `planned_stp_mld`
  - `immediate_gap_mld`
  - `gap_after_planned_mld`
  - `utilization_factor`
  - `reference`
- Injected into `CityWaterReport` as `treatment_gap`.

---

## 5) Mitigation Agent Upgrade (Budgeted + Guidelines)

Updated file: `agents/mitigation_agent.py`

### What changed
- Reworked mitigation model to include:
  - strategy-level `guideline_ref`
  - city-specific STP expansion budget
- Added `_budgeted_stp_upgrade(city, wqi)`:
  - computes residual gap and capex (`STP_COST_PER_MLD_CR`)
  - includes NCAP convergence/funding guidance
- `propose_solutions(...)` now returns:
  - `stp_upgrade_plan`
  - `policy_guidance`
  - `guideline_citations`

---

## 6) Orchestrator Prompt Hard-Grounding

Updated file: `agents/orchestrator_agent.py`

### What changed
- Prompt now explicitly requires:
  - citation tags `[source|page]`
  - citation presence in sector impacts and recommendation
- Added compatibility helper for scenario objects that may be dicts or dataclasses.

---

## 7) Pipeline Output Grounding

Updated file: `main.py`

### What changed
- Added treatment gap fields into `city_rankings` output in `latest_run.json`:
  - `treatment_gap_mld`
  - `effective_stp_mld`
  - `sewage_mld`
  - `stp_gap_reference`
- Existing previously added pollutant and forecasting fields remain included.

---

## 8) Execution + Verification

### Commands run
- `python -m py_compile ...` on all modified modules: passed.
- `python knowledge_base/rag_processor.py`: completed successfully.
- `python main.py`: completed successfully and wrote `latest_run.json`.
- Added `agents/dashboard_agent_pipeline.py` as the dashboard-facing agent contract for the current product scope:
  AQI, Weather, and GHG only.
- The dashboard-facing pipeline writes `artifacts/dashboard_ready.json` with one validated packet per city.
- Full all-city artifact generation uses fast current/risk packets by default and defers ML forecasts to the selected dashboard city on demand.
- WQI remains preserved in the database/backend, but `wqi_display_enabled` is set to `false` and WQI is excluded from dashboard reasoning packets.
- `main.py` now attempts to generate the dashboard-ready artifact after `latest_run.json`.
- `dashboard.py` now reads the dashboard-ready artifact and shows its city-packet/forecast mode status in the sidebar.
- Dashboard LLM reasoning now uses Gemini first, local Gemma through Ollama second, and deterministic rules last.
- Local Gemma is configured with `GEMMA_LOCAL_MODEL=gemma4:e4b`; install/pull the model separately for the fallback to activate.
- Google AI Studio model listing showed Gemma 4 API availability for `gemma-4-26b-a4b-it` and `gemma-4-31b-it`; `gemma-4-e4b-it` was not available for `generateContent`.
- Dashboard reasoning now uses Gemma 4 through the AI Studio API with `GEMMA_API_MODEL=gemma-4-26b-a4b-it` after Gemini fallback attempts.
- Dashboard architecture now has 7 active specialist/orchestration agents:
  AQI, Weather, GHG, Risk Classification, Mitigation Planning, Evidence/RAG, and Dashboard Orchestrator.
- The selected-city dashboard packet now requests realtime AQI/weather through the dashboard agents first, then falls back to stored DB data if the API is unreachable.
- Verified selected-city agent fetch path: Delhi realtime AQI from Open-Meteo AQ and realtime weather from Open-Meteo Forecast returned successfully when network access was allowed.

### ChromaDB rebuild result
- Final log: `Parent-child ChromaDB ready ... with 6680 chunks.`

### latest_run.json verification checks
- Confirmed 20 city records present.
- Confirmed grounded fields present in `city_rankings`, including:
  - `treatment_gap_mld`, `effective_stp_mld`, `sewage_mld`, `stp_gap_reference`
  - `air_source`, `water_source`
  - `aqi_top_pollutants`, `wqi_top_pollutants`
  - `ml_predicted_aqi_2c`, `ml_predicted_wqi_2c`

---

## Runtime Notes / Constraints

- Live external AQI and satellite APIs were blocked in this runtime (`OpenAQ/WAQI/NASA` request failures).
- Water-side still produced grounded outputs via knowledge-base-grounded fallback logic.
- To ensure full pipeline completion in limited runtime, `main.py` execution used orchestrator runtime fallback (`use_llm=False`) while retaining citation-enforced prompt upgrades in orchestrator code.

---

## Files Changed

- `knowledge_base/rag_processor.py`
- `knowledge_base/query_engine.py`
- `config/cities.py`
- `agents/river_quality_agent.py`
- `agents/mitigation_agent.py`
- `agents/orchestrator_agent.py`
- `main.py`
- `walkthrough.md`

---

## 9) Daily AQI/WQI Forecast Dashboard Baselines

Updated files:
- `utils/air_feature_engineering.py`
- `utils/aqi_forecast_model.py`
- `utils/wqi_forecast_model.py`
- `utils/ml_forecaster.py`
- `dashboard.py`

### What changed
- Added city-specific daily AQI forecasting from cleaned `air_daily_summary`.
- Added city-specific daily WQI forecasting from daily aggregates of `water_history`.
- Forecast Lab now supports days/weeks/months with:
  - historical ML AQI baseline
  - pollutant-level AQI endpoint values
  - AQI category and dominant pollutant classified from CPCB AQI breakpoints
  - historical ML WQI baseline where water history exists
  - WQI category and primary water pollutant
- The existing sliders remain as scenario/what-if controls after the historical ML baseline.

### Verification
- `python -m py_compile dashboard.py utils\air_feature_engineering.py utils\aqi_forecast_model.py utils\wqi_forecast_model.py utils\ml_forecaster.py`: passed.
- AQI smoke test: Delhi 30-day forecast trained from 1,150 daily rows and returned AQI/category/dominant pollutant.
- WQI smoke test: Patna 30-day forecast trained from 1,458 daily rows and returned WQI/category/primary pollutant.
- Cities without water history return a clear unavailable status instead of synthetic WQI forecasts.
