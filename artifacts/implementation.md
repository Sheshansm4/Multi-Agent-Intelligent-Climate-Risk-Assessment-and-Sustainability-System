# Implementation

## Project Overview

MAICRAS-India is implemented as a multi-agent climate-risk and sustainability decision-support system for Indian cities. The current implementation focuses on three active analytical tracks:

- Air Quality Index (AQI) analytics and forecasting.
- Weather trend analytics and forecasting.
- Greenhouse-gas (GHG) analytics and forecasting.

Water Quality Index (WQI) data and agents remain in the backend, but WQI visualizations are intentionally not shown in the current dashboard.

## Technology Stack

The system is implemented in Python with the following main components:

- Streamlit for the interactive dashboard.
- SQLite for local structured storage in `knowledge_base/knowledge_base.db`.
- ChromaDB / RAG pipeline for grounded PDF knowledge retrieval.
- Pandas and NumPy for preprocessing and aggregation.
- Plotly for interactive visual analytics.
- Scikit-learn / HistGradientBoostingRegressor-based models for forecasting.
- Gemini / Gemma-compatible LLM reasoning layer for risks and mitigations.
- Open-Meteo / OpenWeather / Climate TRACE / EDGAR-style GHG datasets for external and stored environmental signals.

## Folder-Level Implementation

The project is organized into the following core folders:

- `agents/`: Agent classes for AQI, weather, GHG, evidence retrieval, risk classification, mitigation planning, and orchestration.
- `config/`: City metadata, settings, API keys, and environmental configuration.
- `knowledge_base/`: Data ingestion, PDF processing, RAG processing, SQLite builders, cleaners, and aggregators.
- `utils/`: Forecast models, feature engineering, helper calculations, model evaluation, and GHG analyzers.
- `artifacts/`: Generated reports, architecture notes, and implementation documentation.
- `dashboard.py`: Main Streamlit dashboard application.
- `main.py`: Pipeline entrypoint for running agents and generating dashboard-ready artifacts.

## Data Storage Implementation

The central structured database is:

```text
knowledge_base/knowledge_base.db
```

Important active tables include:

- `air_history`: Stores hourly AQI pollutant history and `composite_aqi` records.
- `air_daily_clean`: Stores cleaned daily AQI pollutant statistics after preprocessing.
- `air_daily_summary`: Stores daily AQI summaries before or alongside cleaning.
- `weather_daily_summary`: Stores daily weather features for forecasting.
- `city_ghg_inventory`: Stores city/FUA GHG inventory records.
- `city_ghg_timeseries`: Stores GHG time-series emissions used for monthly forecasting.

## AQI Implementation

AQI data is implemented using both real-time and historical data.

Real-time AQI:

- Fetched from Open-Meteo Air Quality API where available.
- Pollutants include PM2.5, PM10, NO2, SO2, O3, CO, and NH3.
- Current AQI is calculated using the project helper function `calculate_aqi()`.
- Live values are inserted into the dashboard state for the selected city.

Historical AQI:

- Stored in `air_history`.
- Cleaned and aggregated into `air_daily_clean`.
- Used by `utils/air_feature_engineering.py`.

AQI forecasting:

- Implemented in `utils/aqi_forecast_model.py`.
- Exposed in the dashboard through `safe_aqi_forecast(city, days_ahead)`.
- Forecast length is controlled by the dashboard horizon selector.
- The Climate Mode AQI forecast graph redraws according to selected days, weeks, or months.

Dashboard AQI outputs:

- Current AQI card.
- Forecast AQI card.
- Dominant pollutant card.
- AQI category card.
- Current hourly AQI trend graph from `air_history`.
- Future AQI forecast graph from the ML model.

## Weather Implementation

Weather mode is implemented from historical weather summaries and real-time Open-Meteo weather data.

Weather features:

- Temperature.
- Relative humidity.
- Precipitation / rainfall.
- Wind speed.
- Mean sea-level pressure.

Weather forecasting:

- Implemented in `utils/weather_forecast_model.py`.
- Exposed through `safe_weather_forecast(city, days_ahead)`.
- Uses stored daily historical weather data to predict future weather indicators.

Dashboard weather outputs:

- Current weather indicators.
- Past weather trends.
- Future weather trends.
- Weather risk categories.
- LLM-generated weather risks and mitigations.

## GHG Implementation

GHG analytics are implemented from stored Climate TRACE / EDGAR-style inventory and time-series data.

GHG data sources:

- Climate TRACE city/FUA emissions inventory.
- EDGAR-style gas and sector breakdowns where available.

Stored GHG tables:

- `city_ghg_inventory`.
- `city_ghg_timeseries`.

GHG forecasting:

- Implemented in `utils/ghg_forecast_model.py`.
- Exposed through `safe_ghg_forecast(city, days_ahead)`.
- Monthly emissions are forecasted and shown as historical plus projected GHG trends.

Dashboard GHG outputs:

- GHG pressure score.
- GHG pressure category.
- Latest CO2e inventory.
- Forecast monthly GHG signal.
- EDGAR-style interactive explorer.
- Gas-wise and sector-wise chart views.

GHG analytics are displayed in Climate Mode, not on the main Overview page.

## Climate Mode Implementation

Climate Mode combines AQI signals and GHG signals for climate-risk interpretation.

Current Climate Mode order:

1. AQI cards.
2. AQI hourly and forecast graphs.
3. GHG analytics section.
4. Climate Risks.
5. Sustainability Mitigations.

Climate risks are generated from:

- Current AQI.
- Forecast AQI.
- Dominant air pollutant.
- GHG pressure category.
- Top GHG gas.
- Top GHG emitting sector.
- Grounded climate-risk rules based on IPCC, WHO, CPCB/NCAP, and Climate TRACE references.

Climate mitigations are generated from:

- AQI exposure reduction needs.
- GHG sector reduction priorities.
- Transport, industry, energy, waste, and urban-resilience interventions.

The visible raw LLM reasoning block is removed from Climate Mode to keep the page clean. The backend reasoning object is still generated and retained for downstream use.

## Agentic Implementation

The active dashboard agent architecture is implemented in:

```text
agents/dashboard_agent_pipeline.py
```

Active agents:

- `AQIDashboardAgent`: Fetches or prepares AQI current, historical, and forecast packets.
- `WeatherDashboardAgent`: Prepares weather current, historical, forecast, and risk packets.
- `GHGDashboardAgent`: Reads city GHG inventory, time-series, pressure, and forecast packets.
- `RiskClassificationAgent`: Converts AQI, weather, and GHG signals into risk labels.
- `MitigationPlanningAgent`: Generates sector-based mitigation recommendations.
- `EvidenceRAGAgent`: Adds grounding and source support from the knowledge base.
- `DashboardOrchestratorAgent`: Orchestrates agent packets and writes dashboard-ready output.

The dashboard can load agent artifacts from:

```text
artifacts/dashboard_ready.json
```

If the artifact is missing or stale, the dashboard can generate an on-demand city packet using the orchestrator.

## LLM Reasoning Implementation

The LLM reasoning layer is implemented in `dashboard.py` through `llm_reasoning()`.

Reasoning providers:

- Gemini API when configured.
- Gemma API-compatible fallback when configured.
- Rule-based fallback when LLM access is unavailable.

LLM usage:

- Weather Mode uses LLM reasoning for weather risks, trends, and mitigations.
- Climate Mode generates backend reasoning from AQI + GHG signals but does not show the long reasoning block in the current UI.

The LLM receives structured payloads containing:

- City name.
- Forecast horizon.
- Current values.
- Forecast values.
- Risk classifications.
- Top drivers.
- Grounded source context.
- Recommended mitigation pathways.

## Forecast Horizon Implementation

The dashboard uses a global forecast selector:

- Days.
- Weeks.
- Months.

This selector is converted into `active_days` using `horizon_to_days()`.

The same horizon controls:

- AQI forecast length.
- Weather forecast length.
- GHG forecast horizon.
- Agent packet generation.
- Climate Mode risk and mitigation context.

## Final Dashboard Outcome

The dashboard currently provides:

- National Overview with AQI map, city AQI ranking, AQI cards, and weather overview.
- Weather Mode with current trends, past trends, future forecast, risks, and mitigations.
- Climate Mode with AQI analytics, GHG analytics, climate risks, and sustainability mitigations.
- City Deep-Dive with detailed AQI pollutant values and city risk cards.
- Sectoral Mitigations with sector-wise sustainability actions.

The intended final outcome is a grounded city-level decision-support dashboard that helps users understand:

- Current environmental condition.
- Forecasted AQI, weather, and GHG trends.
- Dominant pollutants and GHG sectors.
- Future climate risks.
- Practical sustainability mitigations for each city.

## Execution

Run the main pipeline:

```bash
python main.py
```

Run the dashboard:

```bash
streamlit run dashboard.py
```

Validate syntax:

```bash
python -m py_compile dashboard.py
```

