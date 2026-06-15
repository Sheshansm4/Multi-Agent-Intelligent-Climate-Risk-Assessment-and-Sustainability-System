# 📊 MAICRAS-India: Architectural Flowchart

This diagram visualizes the flow of information across the 8-agent pipeline.

```mermaid
graph TD
    %% Source Layer
    subgraph Data_Sources[Data Acquisition Layer]
        A1[WAQI/OpenAQ API]
        A2[CPCB WQM Stations]
        A3[NASA FIRMS Satellite]
    end

    %% Integrity Layer
    subgraph Phase_0[Phase 0: Data Integrity]
        B1[Data Processing Agent]
        B2{Sanity Check?}
        B3[Normalization & Imputation]
        B1 --> B2
        B2 -- Error --> B3
        B2 -- Valid --> B4[Internal Standard Schema]
        B3 --> B4
    end

    %% Analytical Layer
    subgraph Phase_1[Phase 1: Analytical Intelligence]
        C1[Vulnerability Agent]
        C2[Policy Agent]
        C3[Scenario Agent - ML Forecast]
    end

    %% Strategic Layer
    subgraph Phase_2[Phase 2: Strategic Solutioning]
        D1[Mitigation Agent]
        D2[Sustainability ROI Algorithm]
    end

    %% Master Layer
    subgraph Phase_3[Phase 3: Collaborative Orchestration]
        E1[Orchestrator Agent - The Brain]
        E2[XAI Narrative Engine]
        E3[Natural Language Ground Truth]
    end

    %% Output
    F[Live Climate Dashboard]

    %% Connections
    Data_Sources --> B1
    B4 --> C1 & C2 & C3
    C1 & C2 & C3 --> D1
    D1 --> D2
    D2 --> E1
    E1 --> E2
    E2 --> E3
    E3 --> F

    %% Styling
    style E1 fill:#f9f,stroke:#333,stroke-width:4px
    style C3 fill:#bbf,stroke:#333,stroke-width:2px
    style B1 fill:#bfb,stroke:#333,stroke-width:2px
```
