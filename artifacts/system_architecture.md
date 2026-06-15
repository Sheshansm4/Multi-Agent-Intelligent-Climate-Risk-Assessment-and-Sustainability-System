# MAICRAS-India: System Architecture

## Multi-Agent Intelligent System for Climate Risks & Sustainability Development

---

## 1. High-Level System Architecture

```mermaid
graph TB
    subgraph External["External Data Sources"]
        WAQI["WAQI API<br/>(World Air Quality Index)"]
        OAQ["OpenAQ API<br/>(Open Air Quality)"]
        CPCB["CPCB Stations<br/>(Central Pollution Control Board)"]
        NASA["NASA FIRMS<br/>(Satellite Fire Detection)"]
        OWM["OpenWeatherMap<br/>(Historical Weather)"]
        PDF["CPCB PDF Reports<br/>(River Data 2022-2024)"]
    end

    subgraph Core["MAICRAS Core Engine - main.py"]
        direction TB
        ORCH["Orchestrator<br/>Agent"]
    end

    subgraph Agents["Specialized Agent Layer"]
        direction LR
        DPA["Data Processing<br/>Agent"]
        AQI["AQI Monitor<br/>Agent"]
        RIV["River Quality<br/>Agent"]
        VUL["Vulnerability<br/>Agent"]
        POL["Policy<br/>Agent"]
        SCE["Scenario<br/>Agent"]
        MIT["Mitigation<br/>Agent"]
    end

    subgraph Intelligence["Intelligence Layer"]
        direction LR
        ML["ML Forecaster<br/>(Random Forest)"]
        RAG["RAG Engine<br/>(ChromaDB + PDFs)"]
        XAI["XAI Narrator<br/>(Explainable AI)"]
    end

    subgraph Output["Presentation Layer"]
        DASH["Streamlit Dashboard"]
        JSON["latest_run.json"]
    end

    External --> DPA
    DPA --> AQI & RIV
    AQI & RIV --> VUL & POL & SCE
    VUL & POL & SCE --> MIT
    MIT --> ORCH
    ML --> SCE
    RAG --> ORCH
    ORCH --> XAI
    XAI --> JSON --> DASH

    style ORCH fill:#e040fb,stroke:#333,stroke-width:3px,color:#fff
    style DPA fill:#66bb6a,stroke:#333,stroke-width:2px,color:#fff
    style ML fill:#42a5f5,stroke:#333,stroke-width:2px,color:#fff
    style RAG fill:#ffa726,stroke:#333,stroke-width:2px,color:#fff
    style XAI fill:#ef5350,stroke:#333,stroke-width:2px,color:#fff
    style DASH fill:#ab47bc,stroke:#333,stroke-width:2px,color:#fff
```

---

## 2. Detailed Agent Communication Flow

```mermaid
sequenceDiagram
    participant U as User / Scheduler
    participant M as main.py
    participant DPA as Data Processing Agent
    participant AQI as AQI Monitor Agent
    participant RIV as River Quality Agent
    participant VUL as Vulnerability Agent
    participant POL as Policy Agent
    participant SCE as Scenario Agent
    participant MIT as Mitigation Agent
    participant ORC as Orchestrator Agent
    participant XAI as XAI Narrative Engine
    participant DB as Dashboard

    U->>M: Trigger 20-City Scan
    
    rect rgb(200, 230, 200)
        Note over M,AQI: Phase 1 - Data Ingestion
        M->>AQI: Fetch Air Data (WAQI/OpenAQ/CPCB)
        AQI-->>M: 20 AirReport Objects
        M->>RIV: Fetch Water Data (Simulation + CPCB PDFs)
        RIV-->>M: 20 WaterReport Objects
    end
    
    rect rgb(200, 220, 240)
        Note over M,DPA: Phase 2 - Data Sanitization
        M->>DPA: Raw Air + Water Reports
        DPA->>DPA: Outlier Clipping, Imputation, Seasonality Injection
        DPA-->>M: Cleaned and Verified Data
    end

    rect rgb(240, 220, 200)
        Note over M,MIT: Phase 3 - Multi-Agent Analysis per city
        loop For Each City - 20 Cities
            M->>VUL: Get Vulnerability Index
            VUL-->>M: Demographics + Socio-Economic Score
            M->>POL: Get Policy Compliance
            POL-->>M: NCAP / Namami Gange Status
            M->>SCE: Predict Future Risk at +2 degrees C
            SCE-->>M: Future AQI, WQI, Tipping Points
            M->>MIT: Propose Sustainability Solutions
            MIT-->>M: ROI-Ranked Interventions
        end
    end

    rect rgb(240, 200, 240)
        Note over M,XAI: Phase 4 - Collaborative Reasoning
        loop For Each City
            M->>ORC: All Agent Reports for City X
            ORC->>ORC: Cross-Sector Nexus Analysis
            ORC->>XAI: Translate to Natural Language
            XAI-->>ORC: Human-Readable Ground Truth
            ORC-->>M: CollaborativeInsight Object
        end
    end

    M->>DB: Write latest_run.json
    DB->>DB: Render Maps, Gauges, Risk Cards
    DB-->>U: Interactive Climate Dashboard
```

---

## 3. Directory and Module Map

```mermaid
graph LR
    subgraph Root["Project Root"]
        main["main.py<br/>8-Agent Orchestrator Pipeline"]
        dash["dashboard.py<br/>Streamlit Visualization"]
        json["latest_run.json<br/>Runtime Data Store"]
    end

    subgraph Agents["agents/"]
        a1["aqi_monitor_agent.py<br/>35 KB - Multi-Source AQI"]
        a2["river_quality_agent.py<br/>28 KB - WQI + River Health"]
        a3["data_processing_agent.py<br/>3 KB - Sanitization Guard"]
        a4["vulnerability_agent.py<br/>5 KB - Socio-Economic Risk"]
        a5["policy_agent.py<br/>4 KB - NCAP/Gange Compliance"]
        a6["scenario_agent.py<br/>3 KB - Climate Forecast"]
        a7["mitigation_agent.py<br/>3 KB - Sustainability ROI"]
        a8["orchestrator_agent.py<br/>12 KB - Master Brain + XAI"]
    end

    subgraph Utils["utils/"]
        u1["ml_forecaster.py<br/>Random Forest Engine"]
        u2["helpers.py<br/>AQI/WQI Calculators"]
        u3["evaluate_ml.py<br/>Confusion Matrix + Accuracy"]
        u4["satellite_fetcher.py<br/>NASA FIRMS Integration"]
    end

    subgraph Config["config/"]
        c1["cities.py<br/>20-City Master Config"]
        c2["settings.py<br/>API Keys + Environment"]
    end

    subgraph KB["knowledge_base/"]
        k1["builder.py<br/>PDF Chunking Pipeline"]
        k2["pdf_extractor.py<br/>Table Parser"]
        k3["rag_processor.py<br/>Embedding Generator"]
        k4["query_engine.py<br/>Semantic Search"]
        k5["chroma_db/<br/>Vector Store"]
        k6["knowledge_base.db<br/>45 MB Ground Truth DB"]
    end

    main --> Agents
    main --> Utils
    main --> Config
    Agents --> KB
    main --> json
    json --> dash

    style main fill:#e040fb,stroke:#333,color:#fff
    style dash fill:#ab47bc,stroke:#333,color:#fff
    style a8 fill:#f48fb1,stroke:#333
    style u1 fill:#90caf9,stroke:#333
    style k6 fill:#ffcc80,stroke:#333
```

---

## 4. Data Flow Architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        S1["WAQI API"]
        S2["OpenAQ"]
        S3["NASA FIRMS"]
        S4["CPCB PDFs<br/>15 Reports, 2022-2024"]
    end

    subgraph Ingestion["Ingestion Layer"]
        I1["AQI Monitor Agent<br/>Fetch - Validate - Score"]
        I2["River Quality Agent<br/>Fetch - Calculate WQI"]
        I3["Satellite Fetcher<br/>Fire Detection Clusters"]
        I4["PDF Extractor<br/>Table Parsing + RAG"]
    end

    subgraph Processing["Processing Layer"]
        P1["Data Processing Agent"]
        P2["Outlier Detection<br/>Physics-Based Limits"]
        P3["Missing Value<br/>Imputation"]
        P4["Seasonality<br/>Feature Injection"]
    end

    subgraph Analysis["Analysis Layer"]
        A1["Vulnerability<br/>Assessment"]
        A2["Policy<br/>Compliance Check"]
        A3["ML Forecaster<br/>RF-Season Model"]
        A4["Scenario Agent<br/>+2 deg C Projection"]
    end

    subgraph Decision["Decision Layer"]
        D1["Mitigation ROI<br/>Calculator"]
        D2["Cross-Sector<br/>Nexus Engine"]
        D3["XAI Natural<br/>Language Generator"]
    end

    subgraph Presentation["Presentation Layer"]
        V1["Interactive Map<br/>20-City Risk View"]
        V2["AQI/WQI Gauges<br/>6-Tier Classification"]
        V3["AI Recommendation<br/>Ground Truth Narrative"]
        V4["Sectoral Impact<br/>Cards"]
    end

    S1 & S2 --> I1
    S3 --> I3
    S4 --> I4

    I1 & I2 & I3 --> P1
    P1 --> P2 --> P3 --> P4

    P4 --> A1 & A2 & A3
    A3 --> A4

    A1 & A2 & A4 --> D1
    D1 --> D2 --> D3

    D3 --> V1 & V2 & V3 & V4

    style P1 fill:#66bb6a,stroke:#333,color:#fff
    style A3 fill:#42a5f5,stroke:#333,color:#fff
    style D2 fill:#e040fb,stroke:#333,color:#fff
    style D3 fill:#ef5350,stroke:#333,color:#fff
```

---

## 5. Agent Responsibility Matrix

| # | Agent | Input | Algorithm | Output | Key File |
|---|-------|-------|-----------|--------|----------|
| 1 | **AQI Monitor** | WAQI/OpenAQ/CPCB APIs | Multi-source fetch with fallback chain | AirReport (AQI, PM2.5, NO2, Alerts) | aqi_monitor_agent.py |
| 2 | **River Quality** | CPCB WQM + Simulation | Weighted Arithmetic WQI Index | WaterReport (WQI, BOD, DO, pH) | river_quality_agent.py |
| 3 | **Data Processor** | Raw Air + Water Reports | Outlier Clipping + Seasonal Injection | Sanitized Schema (Verified Flag) | data_processing_agent.py |
| 4 | **Vulnerability** | Census + Demographics | Composite Vulnerability Index | Vulnerability Score (0.0 - 1.0) | vulnerability_agent.py |
| 5 | **Policy** | AQI/WQI + Legal DB | NCAP/Namami Gange Threshold Check | Compliance Status + Targets | policy_agent.py |
| 6 | **Scenario** | Current Metrics + Delta Temp | Heat-Stagnation-Concentration Model | Future AQI/WQI + Tipping Points | scenario_agent.py |
| 7 | **Mitigation** | All Metrics + Strategy DB | ROI = Delta Risk / Cost in Crores | Ranked Interventions + Cost | mitigation_agent.py |
| 8 | **Orchestrator** | All 7 Agent Reports | Cross-Sector Nexus + XAI Narrative | CollaborativeInsight (Natural Language) | orchestrator_agent.py |

---

## 6. Knowledge Base Architecture (RAG Pipeline)

```mermaid
flowchart TD
    subgraph Input["CPCB Source Documents"]
        PDF1["River Data 2022-2024"]
        PDF2["Canal Data 2023-2024"]
        PDF3["Drains/STPs Data 2022-2024"]
        PDF4["Pond/Tanks Data 2022-2024"]
        PDF5["NWMP Report 2022"]
    end

    subgraph RAG["RAG Pipeline"]
        EXT["pdf_extractor.py<br/>Table + Text Extraction"]
        CHUNK["builder.py<br/>Document Chunking<br/>500 tokens, 50 overlap"]
        EMBED["rag_processor.py<br/>Embedding Generation"]
        STORE["ChromaDB<br/>Vector Store"]
        QUERY["query_engine.py<br/>Semantic Search"]
    end

    subgraph Consumer["Consumers"]
        ORC["Orchestrator Agent<br/>Evidence Retrieval"]
        DASH["Dashboard<br/>Ground Truth Display"]
    end

    PDF1 & PDF2 & PDF3 & PDF4 & PDF5 --> EXT
    EXT --> CHUNK --> EMBED --> STORE
    STORE --> QUERY
    QUERY --> ORC --> DASH

    style STORE fill:#ffa726,stroke:#333,color:#fff
    style QUERY fill:#42a5f5,stroke:#333,color:#fff
    style ORC fill:#e040fb,stroke:#333,color:#fff
```

---

## 7. Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Streamlit + Plotly | Interactive Dashboard, Maps, Gauges |
| **Backend** | Python 3.11 | Agent Orchestration and Data Pipeline |
| **ML Engine** | scikit-learn (Random Forest) | AQI/WQI Forecasting (93% Accuracy) |
| **Vector DB** | ChromaDB | RAG-based Evidence Retrieval |
| **Knowledge Base** | 15 CPCB PDFs (45 MB) | Ground Truth Water Quality Data |
| **APIs** | WAQI, OpenAQ, NASA FIRMS, OpenWeatherMap | Real-time Environmental Data |
| **Visualization** | Plotly Express + Mapbox | Geospatial Risk Mapping |
| **Configuration** | python-dotenv | Secure API Key Management |

---

## 8. Deployment Architecture

```mermaid
graph TB
    subgraph Local["Local Development"]
        ENV[".env<br/>API Keys"]
        VENV[".venv<br/>Virtual Environment"]
        MAIN["python main.py<br/>8-Agent Scan"]
        DASH["streamlit run dashboard.py<br/>Port 8501"]
    end

    subgraph Runtime["Runtime Flow"]
        MAIN -->|Writes| JSON["latest_run.json"]
        JSON -->|Reads| DASH
        DASH -->|Serves| BROWSER["Browser<br/>localhost:8501"]
    end

    ENV --> MAIN
    VENV --> MAIN & DASH

    style MAIN fill:#66bb6a,stroke:#333,color:#fff
    style DASH fill:#ab47bc,stroke:#333,color:#fff
    style JSON fill:#ffa726,stroke:#333
```
