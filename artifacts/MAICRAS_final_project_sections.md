# MAICRAS-India Final Project Sections

## Basis of Preparation

This document is prepared by analysing the uploaded reference report `Deekshith-P2-R2-Final_complete.pdf` and adapting its chapter-wise academic structure to the MAICRAS-India project. The uploaded report follows a clear report flow: System Design and Architecture, Methodology, Implementation, Results and Discussion, and Conclusion. The same structure is used here, but the technical content is generated specifically for the current MAICRAS implementation: AQI analytics, weather analytics, GHG analytics, multi-agent orchestration, ML forecasting, RAG-based grounding, Gemini/Gemma reasoning, and Streamlit dashboard output.

---

# Chapter 4
# System Design and Architecture

## 4.1 High-Level System Architecture

MAICRAS-India is designed as a multi-agent intelligent decision-support system for assessing climate risks and sustainability mitigations across Indian cities. The system integrates environmental data ingestion, database storage, feature engineering, machine-learning forecasting, agentic analysis, retrieval-augmented grounding, LLM reasoning, and dashboard visualization into a single workflow.

The current dashboard implementation focuses on three active analytical modes:

- AQI analytics and forecasting.
- Weather trend analytics and forecasting.
- Greenhouse-gas analytics and forecasting.

Water Quality Index related data and backend modules are retained in the project, but WQI is intentionally excluded from the current dashboard display as per the latest project scope.

The architecture follows a layered pipeline:

1. Data Source Layer.
2. Ingestion and Storage Layer.
3. Cleaning and Feature Engineering Layer.
4. Forecasting and Classification Layer.
5. Agentic Reasoning Layer.
6. Dashboard and Decision-Support Layer.

## 4.2 End-to-End Architecture Flow

```mermaid
graph TD
    A[External and Stored Data Sources] --> B[Ingestion Scripts]
    B --> C[SQLite Knowledge Database]
    C --> D[Cleaning and Daily Aggregation]
    D --> E[Feature Engineering]
    E --> F1[AQI Forecast Model]
    E --> F2[Weather Forecast Model]
    E --> F3[GHG Forecast Model]
    F1 --> G[Dashboard Agent Pipeline]
    F2 --> G
    F3 --> G
    C --> H[RAG Knowledge Base]
    H --> G
    G --> I[Risk Classification Agent]
    I --> J[Mitigation Planning Agent]
    J --> K[Gemini/Gemma Reasoning Layer]
    K --> L[Streamlit Dashboard]
    G --> L
```

## 4.3 Data Source Layer

The system uses multiple source categories:

- Open-Meteo Air Quality API for real-time AQI pollutant data.
- Open-Meteo Forecast API for real-time weather values.
- OpenWeather and Open-Meteo stored history for weather and air data.
- Climate TRACE city/FUA greenhouse-gas inventory and time-series data.
- EDGAR-style GHG gas and sector breakdowns for interactive GHG visualization.
- Official PDF documents from CPCB, CGWB, NCAP and related sources for knowledge-base grounding.

The uploaded reference PDF emphasizes the importance of grounding and structural alignment in RAG pipelines. MAICRAS applies the same principle by grounding environmental reasoning in stored database records, official PDF-derived knowledge, and structured agent payloads.

## 4.4 Storage Architecture

The structured data store is implemented using SQLite:

```text
knowledge_base/knowledge_base.db
```

Important tables include:

| Table | Purpose | Current Coverage |
|---|---|---|
| `air_history` | Hourly AQI and pollutant history | 1,771,360 rows, 87 cities, 2023-03-26 to 2026-05-27 |
| `air_daily_clean` | Cleaned daily AQI pollutant summaries | 757,873 rows, 87 cities, 2023-03-26 to 2026-05-27 |
| `weather_daily_summary` | Daily weather variable summaries | 2,012,440 rows, 87 cities, 2020-01-01 to 2026-05-27 |
| `city_ghg_inventory` | City/FUA GHG inventory records | 15,660 rows, 87 cities, 2021 to 2025 |
| `city_ghg_timeseries` | Monthly GHG time-series records | 20,880 rows, 87 cities, 2021-01 to 2025-12 |

## 4.5 Component Design

### 4.5.1 AQI Component

The AQI component retrieves air pollutants including PM2.5, PM10, NO2, SO2, O3, CO, and NH3. The system calculates AQI using pollutant sub-index logic and identifies the dominant pollutant from the highest AQI sub-index.

The component supports:

- Real-time AQI values for selected cities.
- Hourly AQI trend visualization from `air_history`.
- Clean daily training features from `air_daily_clean`.
- ML-based AQI forecasting for selected days, weeks, or months.
- AQI category classification using deterministic ranges.

### 4.5.2 Weather Component

The weather component uses temperature, humidity, precipitation, wind speed, and mean sea-level pressure. It supports both current values and historical daily summaries.

The weather component provides:

- Current weather indicators.
- Past weather trends.
- Future weather forecasts.
- Weather risk categories.
- LLM-generated explanation of weather risks and mitigations.

### 4.5.3 GHG Component

The GHG component reads Climate TRACE / EDGAR-style records from the database. It calculates city-level GHG pressure and visualizes gas-wise and sector-wise emissions.

The active GHG indicators include:

- CO2.
- CH4.
- N2O.
- CO2e total emissions.
- Sector-wise emissions.
- Monthly GHG forecast.

### 4.5.4 Agentic Layer

The dashboard agent pipeline is implemented in:

```text
agents/dashboard_agent_pipeline.py
```

It contains:

- `AQIDashboardAgent`.
- `WeatherDashboardAgent`.
- `GHGDashboardAgent`.
- `RiskClassificationAgent`.
- `MitigationPlanningAgent`.
- `EvidenceRAGAgent`.
- `DashboardOrchestratorAgent`.

Each agent has a defined responsibility and produces structured output. The orchestrator combines all agent outputs into a dashboard-ready packet.

### 4.5.5 LLM Reasoning Layer

The LLM reasoning layer uses Gemini when configured, Gemma-compatible API fallback when available, and rule-based fallback when API access is unavailable. The LLM is not allowed to invent real-time environmental values; it reasons only from structured AQI, weather, GHG, forecast, and source-grounding payloads.

### 4.5.6 Presentation Layer

The Streamlit dashboard is implemented in:

```text
dashboard.py
```

The latest dashboard layout includes:

- National Overview.
- Weather Mode.
- Climate Mode.
- City Deep-Dive.
- Sectoral Mitigations.

Climate Mode currently follows this order:

1. AQI cards.
2. AQI hourly trend and AQI forecast graphs.
3. GHG analytics.
4. Climate risks.
5. Sustainability mitigations.

---

# Chapter 5
# Methodology

## 5.1 Research Methodology Overview

The methodology follows a hybrid intelligence approach combining data engineering, deterministic environmental classification, machine-learning forecasting, agentic orchestration, RAG grounding, and LLM-based explanation.

The complete methodology is divided into six phases:

1. Data collection and ingestion.
2. Data cleaning and aggregation.
3. Feature engineering.
4. Forecast modeling.
5. Agent-based risk and mitigation generation.
6. Dashboard visualization and decision support.

## 5.2 Data Collection

Data is collected or stored from multiple environmental domains.

### AQI Data

AQI data is obtained from Open-Meteo Air Quality API and stored historical air-quality sources. Pollutants are mapped into a unified schema to ensure consistency across current and historical records.

### Weather Data

Weather data is collected using Open-Meteo and stored in daily summary form. The selected variables are temperature, relative humidity, rainfall/precipitation, wind speed, and pressure.

### GHG Data

GHG data is stored from Climate TRACE / EDGAR-style city and functional urban area records. The data includes inventory year, sector, gas, native emissions, and CO2e-equivalent emissions.

### Knowledge Base Documents

Official PDF documents are processed through the knowledge-base pipeline. These include CPCB, CGWB, NCAP and other environmental policy or standards documents. The RAG layer supports grounded evidence retrieval for policies, standards, and mitigation framing.

## 5.3 Data Preprocessing

The preprocessing stage standardizes raw data before it reaches the forecasting and dashboard layers.

AQI preprocessing includes:

- Pollutant schema mapping.
- Missing value checks.
- Outlier validation.
- Daily aggregation.
- Clean feature construction.
- AQI category assignment.

Weather preprocessing includes:

- Variable-level daily aggregation.
- Unit consistency checks.
- Missing value handling.
- City/date pivoting for model input.

GHG preprocessing includes:

- City and sector normalization.
- Gas-wise emission extraction.
- CO2e conversion.
- Monthly time-series construction.
- Removal of records without usable emissions values.

## 5.4 Feature Engineering

### AQI Feature Engineering

AQI features are generated in `utils/air_feature_engineering.py`. The target feature is `target_aqi`, built from cleaned pollutant summaries and computed AQI values. Pollutant features include PM2.5, PM10, nitrogen dioxide, sulphur dioxide, ozone, carbon monoxide, and ammonia.

### Weather Feature Engineering

Weather features are prepared from `weather_daily_summary`. The system pivots daily rows into city-date feature vectors containing temperature, humidity, precipitation, wind speed, and pressure.

### GHG Feature Engineering

GHG features are generated from city-level monthly emissions. The model uses city, year, month, sector/gas aggregated information, and historical emission trends to forecast monthly emissions.

## 5.5 Forecasting Methodology

The project uses three separate forecasting models because AQI, weather, and GHG have different temporal behavior and variable structures.

### AQI Forecasting

AQI forecasting is implemented in:

```text
utils/aqi_forecast_model.py
```

The model predicts future AQI and pollutant values for the selected horizon. The dashboard horizon selector converts days, weeks, or months into a number of forecast days.

### Weather Forecasting

Weather forecasting is implemented in:

```text
utils/weather_forecast_model.py
```

The model predicts future weather variables and classifies weather risk based on the forecast endpoint.

### GHG Forecasting

GHG forecasting is implemented in:

```text
utils/ghg_forecast_model.py
```

The model forecasts monthly emissions and supports the GHG trend chart in Climate Mode.

## 5.6 Classification Methodology

The system uses deterministic category rules after forecasting.

AQI classification:

| AQI Range | Category |
|---:|---|
| 0-100 | Good |
| 101-200 | Moderate |
| 201-300 | Poor |
| 301-400 | Unhealthy |
| 401-500 | Severe |
| >500 | Hazardous |

Weather classification:

- Temperature category.
- Rainfall category.
- Wind category.
- Overall weather risk.

GHG classification:

- Managed.
- Elevated.
- High.
- Critical.

These classifications are used by the risk and mitigation agents.

## 5.7 Agentic Methodology

The agent methodology follows a structured flow:

```text
AQI Agent -> Weather Agent -> GHG Agent -> Risk Classification Agent -> Mitigation Planning Agent -> Evidence RAG Agent -> Dashboard Orchestrator
```

Each agent receives a limited, specific input and returns a structured result. This avoids uncontrolled LLM behavior and makes the final dashboard output explainable.

## 5.8 LLM Reasoning Methodology

The LLM receives structured JSON-like payloads containing current values, forecast values, categories, dominant pollutants, GHG sectors, and source notes. It generates explanatory text only from these inputs.

The project uses the LLM mainly for:

- Explaining weather risks and mitigations.
- Creating climate-risk and sustainability-mitigation reasoning internally.
- Summarizing the relationship between AQI, GHG pressure, and future climate risk.

In the current Climate Mode UI, long raw LLM reasoning text is hidden to keep the dashboard clean. The user sees card-based risks and mitigations instead.

## 5.9 Evaluation Methodology

The project evaluates forecasting models using held-out backtesting. Metrics include:

- Mean Absolute Error.
- Root Mean Squared Error.
- R2 score.
- Category accuracy where applicable.
- MAPE for GHG emissions.

---

# Chapter 6
# Implementation

## 6.1 Environment and Dependencies

The project is implemented in Python and uses Streamlit for the dashboard. Key libraries include Pandas, NumPy, Plotly, SQLite, Scikit-learn, ChromaDB/RAG utilities, and LLM API clients.

Main execution files:

| File | Role |
|---|---|
| `main.py` | Runs the main agent pipeline and writes output artifacts |
| `dashboard.py` | Streamlit dashboard application |
| `agents/dashboard_agent_pipeline.py` | Dashboard-ready agent orchestration |
| `utils/aqi_forecast_model.py` | AQI forecasting model |
| `utils/weather_forecast_model.py` | Weather forecasting model |
| `utils/ghg_forecast_model.py` | GHG forecasting model |
| `knowledge_base/rag_processor.py` | PDF/RAG processing |
| `knowledge_base/air_quality_cleaner.py` | AQI cleaning pipeline |

## 6.2 Stage 1 - Data Ingestion

Data ingestion is handled by scripts in the `knowledge_base/` folder and agent modules. AQI, weather, and GHG records are fetched, parsed, normalized, and inserted into SQLite.

Important ingestion scripts include:

- `open_meteo_air_ingestor.py`.
- `open_meteo_weather_ingestor.py`.
- `openweather_air_ingestor.py`.
- `ghg_inventory_ingestor.py`.
- `rag_processor.py`.

## 6.3 Stage 2 - Cleaning and Aggregation

The AQI data pipeline cleans pollutant records and creates daily summaries. The weather pipeline creates daily variable summaries. GHG records are converted into annual inventory and monthly time-series form.

The cleaned tables are then used by feature engineering modules.

## 6.4 Stage 3 - Forecast Model Implementation

### AQI Model

The AQI model uses cleaned daily AQI features. It forecasts future AQI and pollutant values recursively for the selected forecast horizon.

Output fields include:

- `predicted_aqi`.
- `aqi_category`.
- `dominant_pollutant`.
- `daily` forecast rows.
- Forecasted pollutant values.

### Weather Model

The weather model forecasts temperature, humidity, precipitation, wind speed, and pressure. It also classifies future weather risk.

### GHG Model

The GHG model forecasts monthly emissions from `city_ghg_timeseries`. It supports GHG charts and climate-pressure interpretation.

## 6.5 Stage 4 - Agent Implementation

The agent layer creates structured packets for the dashboard. The orchestrator is responsible for calling individual agents and combining their outputs.

The final packet includes:

- AQI current and forecast section.
- Weather current and forecast section.
- GHG current and forecast section.
- Risk classification section.
- Mitigation section.
- Evidence/source section.
- Agent trace.

## 6.6 Stage 5 - Dashboard Implementation

The dashboard is implemented in Streamlit and Plotly.

### National Overview

Displays:

- AQI map.
- Most polluted city ranking.
- AQI city cards.
- Weather overview.

### Weather Mode

Displays:

- Current weather indicators.
- Past weather trends.
- Future weather trends.
- Weather categories.
- LLM-generated weather risks and mitigations.

### Climate Mode

Displays:

- Current AQI.
- Forecast AQI.
- Dominant pollutant.
- AQI category.
- Hourly AQI trend graph.
- AQI forecast graph controlled by the forecast horizon slider.
- GHG analytics and EDGAR-style explorer.
- Climate risk cards.
- Sustainability mitigation cards.

### City Deep-Dive

Displays detailed pollutant values and city-specific AQI risk information.

### Sectoral Mitigations

Displays sustainability actions for affected sectors.

## 6.7 Stage 6 - LLM Integration

LLM integration is implemented through a controlled reasoning function. The reasoning layer receives structured data and returns summaries, trends, risks, mitigations, and evidence notes. Gemini is used when available, with Gemma-compatible fallback and rule fallback.

## 6.8 Implementation Workflow Summary

| Stage | Module | Input | Output |
|---|---|---|---|
| 1 | Ingestion scripts | APIs, PDFs, CSVs | Raw SQLite tables |
| 2 | Cleaning scripts | Raw AQI/weather/GHG rows | Clean daily and monthly tables |
| 3 | Feature engineering | Clean tables | Model-ready features |
| 4 | Forecast models | City and horizon | Future AQI, weather, GHG values |
| 5 | Dashboard agents | Forecast/current packets | Risk and mitigation packets |
| 6 | LLM reasoning | Structured payload | Explanatory risks and mitigations |
| 7 | Streamlit dashboard | Agent/model outputs | Interactive decision-support UI |

---

# Chapter 7
# Results and Discussion

## 7.1 Experimental Setup

The forecasting models were evaluated using held-out backtesting. The evaluation report was generated on 2026-05-28 and stored in:

```text
artifacts/model_evaluation_report.md
```

The project currently contains 87-city coverage for AQI, weather, and GHG tables.

## 7.2 AQI Forecasting Results

AQI model details:

- Source: `air_daily_clean via utils.air_feature_engineering`.
- Model: `HistGradientBoostingRegressor one-step held-out backtest`.
- Train rows: 63,930.
- Test rows: 15,983.
- Total rows: 79,913.
- Cities: 87.
- Date range: 2023-11-13 to 2026-05-26.

| Target | MAE | RMSE | R2 |
|---|---:|---:|---:|
| target_aqi | 29.5908 | 43.6325 | 0.8292 |
| PM2.5 | 15.8804 | 27.6340 | 0.8274 |
| PM10 | 18.3589 | 30.6757 | 0.8252 |
| NO2 | 1.8821 | 3.2881 | 0.7792 |
| SO2 | 1.6875 | 3.1132 | 0.6690 |
| O3 | 11.7581 | 17.2772 | 0.6810 |
| CO | 68.0370 | 130.0570 | 0.8554 |
| NH3 | 2.6283 | 6.7614 | 0.6288 |

AQI category accuracy is 0.6838.

Discussion: The AQI model shows strong predictive performance for overall AQI, PM2.5, PM10, and CO, with R2 values above 0.82 for several targets. Category accuracy is lower than regression R2 because small numerical changes near category boundaries can shift a sample into a different class. This is expected in environmental classification where thresholds are discrete but pollutant values are continuous.

## 7.3 Weather Forecasting Results

Weather model details:

- Source: `weather_daily_summary`.
- Model: `HistGradientBoostingRegressor one-step held-out backtest`.
- Train rows: 47,931.
- Test rows: 11,983.
- Total rows: 59,914.
- Cities: 86.
- Date range: 2024-06-29 to 2026-05-26.

| Target | MAE | RMSE | R2 |
|---|---:|---:|---:|
| temperature_2m | 0.7852 | 1.0533 | 0.9705 |
| relative_humidity_2m | 4.8952 | 6.4824 | 0.8660 |
| precipitation | 0.0888 | 0.2614 | 0.1821 |
| wind_speed_10m | 1.6311 | 2.1685 | 0.4943 |
| pressure_msl | 1.0123 | 1.3399 | 0.9148 |

Weather risk category accuracy is 0.9369.

Discussion: Temperature and pressure forecasting are highly accurate, with R2 values above 0.91. Humidity also performs strongly. Precipitation has a low R2 because rainfall is sparse, event-driven, and harder to predict using daily tabular historical features. However, the overall weather risk category accuracy is high, indicating that the model is useful for dashboard-level weather risk classification.

## 7.4 GHG Forecasting Results

GHG model details:

- Source: `city_ghg_timeseries`.
- Model: `HistGradientBoostingRegressor one-step monthly held-out backtest`.
- Train rows: 4,106.
- Test rows: 1,027.
- Total rows: 5,133.
- Cities: 87.
- Date range: 2021-01-01 to 2025-11-01.

| Target | MAE | RMSE | R2 | Extra |
|---|---:|---:|---:|---|
| emissions_ton | 45,367.1329 | 101,791.4203 | 0.9987 | MAPE = 5.7324% |

Discussion: The GHG model achieves very high R2 because monthly emissions follow smoother temporal and sectoral patterns than short-term air pollution or rainfall. The MAPE of 5.7324% indicates that GHG forecasting is suitable for medium-term dashboard projection and policy prioritization.

## 7.5 Dashboard Results

The dashboard now provides an integrated decision-support workflow rather than a simple monitoring screen.

Key visible outcomes include:

- City-level AQI current value and forecast value.
- Dominant pollutant identification.
- AQI category classification.
- AQI hourly trend and forecast graph controlled by the forecast horizon selector.
- Weather current and future trend analysis.
- GHG pressure and emissions explorer.
- Climate risk cards after AQI and GHG analytics.
- Sustainability mitigation cards below climate risks.

## 7.6 Discussion of System Strengths

The main strengths of the system are:

1. Multi-domain environmental integration: AQI, weather, and GHG are analyzed together.
2. City-level coverage: The database currently supports 87 cities.
3. Forecast-based decision support: Users can select days, weeks, or months and view future trends.
4. Agentic modularity: Each agent has a clear responsibility and output contract.
5. Grounded reasoning: LLM output is constrained by structured data and approved source context.
6. Dashboard usability: The final UI separates overview, weather mode, climate mode, city deep-dive, and mitigation views.

## 7.7 Limitations

Current limitations include:

- Real-time AQI and weather access depends on API availability and rate limits.
- GHG data is inventory/time-series based and is not real-time sensor data.
- Precipitation prediction remains difficult due to event sparsity.
- WQI is not displayed in the current dashboard, although backend data remains available.
- LLM output quality depends on the configured Gemini/Gemma model and API availability.

---

# Chapter 8
# Conclusion

This project successfully implements MAICRAS-India, a multi-agent intelligent system for climate-risk and sustainability decision support. Inspired by structured report and pipeline design principles from the uploaded reference PDF, MAICRAS adopts a staged architecture that transforms raw environmental data into cleaned features, forecasted indicators, classified risks, agentic recommendations, and dashboard-ready explanations.

The system integrates AQI, weather, and GHG analytics into a unified city-level workflow. AQI forecasting uses cleaned daily pollutant history, weather forecasting uses daily meteorological summaries, and GHG forecasting uses city-level monthly emissions data. The resulting forecasts are converted into interpretable categories and displayed through an interactive Streamlit dashboard.

The project demonstrates strong technical outcomes. AQI forecasting achieves an R2 of 0.8292 for target AQI, weather forecasting achieves an R2 of 0.9705 for temperature and 0.9148 for pressure, and GHG forecasting achieves an R2 of 0.9987 with MAPE of 5.7324%. These results show that the implemented models are suitable for decision-support forecasting, especially when combined with deterministic category rules and agent-based mitigation planning.

The agentic architecture improves modularity and explainability. The AQI, Weather, and GHG agents prepare domain-specific packets; the Risk Classification Agent determines priority; the Mitigation Planning Agent maps risks to actions; the Evidence RAG Agent provides source-grounding constraints; and the Dashboard Orchestrator combines everything into a structured output. This design prevents the LLM from acting as an uncontrolled generator and instead uses it as a reasoning layer over verified environmental data.

The final dashboard outcome is a practical climate-risk interface where users can select a city and forecast horizon, observe current and future AQI, inspect weather trends, explore GHG emissions, and review climate risks and sustainability mitigations. The system therefore bridges the gap between environmental monitoring and actionable sustainability planning.

## Future Scope

Future improvements can include:

1. Reintroducing WQI as a separate optional mode after reliable real water-quality coverage is established.
2. Adding more official city-level GHG inventories where available.
3. Improving precipitation forecasting using external forecast ensembles or deep temporal models.
4. Adding confidence intervals to AQI, weather, and GHG forecasts.
5. Deploying the system as a cloud-hosted dashboard with scheduled ingestion jobs.
6. Expanding RAG source citations directly into mitigation cards.
7. Adding city-specific sustainability cost-benefit scoring for mitigation planning.

In conclusion, MAICRAS-India provides a scalable and explainable framework for assessing urban climate risks and sustainability pathways using multi-agent intelligence, grounded data, machine-learning forecasts, and interactive dashboard analytics.
