# MAICRAS-India System Architecture Diagram

```mermaid
flowchart TB
    %% =========================
    %% External Data Sources
    %% =========================
    subgraph S0[External Data Sources]
        DS1[WAQI / OpenAQ / CPCB Air APIs]
        DS2[CPCB WQM / Data.gov / PDF Reports]
        DS3[NASA FIRMS Satellite Fire Data]
    end

    %% =========================
    %% Knowledge Layer
    %% =========================
    subgraph S1[Knowledge & Memory Layer]
        KB1[knowledge_base.db (SQLite)]
        KB2[Chroma Vector DB]
        KB3[RAG Query Engine]
        KB4[KB Builder + PDF Extractor + RAG Processor]
    end

    %% =========================
    %% Agentic Pipeline
    %% =========================
    subgraph S2[8-Agent Intelligence Pipeline]
        A1[AQI Monitor Agent]
        A2[River Quality Agent]
        A3[Data Processing Agent]
        A4[Vulnerability Agent]
        A5[Policy Agent]
        A6[Scenario Agent (+2.0C Projections)]
        A7[Mitigation Agent (ROI Strategies)]
        A8[Orchestrator Agent (XAI + Synthesis)]
    end

    %% =========================
    %% Utilities & Models
    %% =========================
    subgraph S3[Utility & Model Layer]
        U1[helpers.py (AQI/WQI/Risk Formulas)]
        U2[ml_forecaster.py (RF-based Module)]
    end

    %% =========================
    %% Output Layer
    %% =========================
    subgraph S4[Output & Presentation]
        O1[latest_run.json]
        O2[Streamlit Dashboard]
        O3[City Rankings + AI Insights]
    end

    %% -------- Data ingestion --------
    DS1 --> A1
    DS2 --> A2
    DS3 --> A1

    %% -------- KB population / retrieval --------
    DS2 --> KB4
    KB4 --> KB1
    KB4 --> KB2
    KB2 --> KB3
    KB1 --> A2
    KB1 --> A4
    KB3 --> A8

    %% -------- Main processing chain --------
    A1 --> A3
    A2 --> A3
    A3 --> A4
    A3 --> A5
    A3 --> A6
    A4 --> A7
    A5 --> A7
    A6 --> A7
    A7 --> A8

    %% -------- Shared methods --------
    U1 --> A1
    U1 --> A2
    U1 --> A7
    U2 -. optional integration .-> A6

    %% -------- Final outputs --------
    A8 --> O1
    O1 --> O2
    O2 --> O3

    %% -------- Styling --------
    style A8 fill:#ffe9c6,stroke:#a36a00,stroke-width:2px
    style A3 fill:#dff3ff,stroke:#1e6fa8,stroke-width:2px
    style A6 fill:#efe3ff,stroke:#6d3fb5,stroke-width:2px
    style A7 fill:#e3ffe8,stroke:#2f8f46,stroke-width:2px
    style KB3 fill:#fff6dc,stroke:#9d7b1f,stroke-width:2px
```

