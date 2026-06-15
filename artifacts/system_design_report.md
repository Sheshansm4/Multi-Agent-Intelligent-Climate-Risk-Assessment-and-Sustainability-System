# 🏗️ MAICRAS-India: System Design & Working Principle

---

## 1. System Architecture: The "8-Agent Pipeline"
The system is designed as a **Decentralized Multi-Agent System (MAS)** where specialized autonomous agents collaborate to solve a compounding climate crisis.

| Phase | Agent | Working Principle |
| :--- | :--- | :--- |
| **Ingestion** | **AQI & River Agents** | Heterogeneous data fetching from WAQI, OpenAQ, and CPCB Station APIs. |
| **Integrity** | **Data Processor (DPA)** | **Algorithm: Outlier Clipping & Imputation.** Sanitizes raw data and injects seasonal "Winter/Month" features. |
| **Context** | **Vuln & Policy Agents** | Cross-references real-time data with socio-economic vulnerability (Demographics) and legal frameworks (NCAP/Namami Gange). |
| **Prediction** | **Scenario Agent** | **Algorithm: RF-Season (Random Forest).** Predicts future states using a **Heat-Stagnation model** at +2.0°C. |
| **Solution** | **Mitigation Agent** | **Algorithm: ROI-Sustainability Ranking.** Calculates % risk reduction per Crore spent on interventions (STPs, EVs). |
| **Reasoning** | **Orchestrator Agent** | **Algorithm: Collaborative XAI (Explainable AI).** Synthesizes all agent outputs into a Natural Language strategic narrative. |

---

## 2. The Core Algorithm: RF-Season (Random Forest with Seasonality)
To achieve high accuracy, the system uses a modified Random Forest Regressor:

$$Y_{forecast} = \alpha + \beta_{1}(PM2.5) + \beta_{2}(NO2) + \gamma(Seasonality) + \delta(Stagnation)$$

*   **Seasonality ($\gamma$)**: A binary "Winter Flag" $[1/0]$ and Month-index $[1-12]$. This accounts for the Indo-Gangetic Plain's winter inversion where pollutants are trapped.
*   **Stagnation ($\delta$)**: A climate constant that increases linearly with temperature to simulate reduced wind-dispersion in a warming world.

---

## 3. Working Principle: The Reasoning Cycle
1.  **Data-Grounding**: The system never "hallucinates" because Phase 0 (Data Processing) anchors the entire cycle to **Ground Truth** sensors.
2.  **Cross-Sector Nexus**: Unlike traditional systems that look at Air or Water separately, MAICRAS identifies a **"Nexus"** (e.g., how low river flow impacts industrial effluent concentration).
3.  **Explainability (XAI)**: The final output is generated via **Data-Narrative Synthesis**, translating technical floating-point values into the Human-Readable Ground Truth reports found in the dashboard.

---

## 4. Scientific Innovation: Heat-Stagnation-Concentration Model
This is the "Method" for your future risk prediction. At $+2.0^\circ C$:
*   **Air**: It simulates **Photochemical Ozone Acceleration**.
*   **Water**: It simulates **Evaporation-based Pollutant Concentration**, predicting BOD spikes even if discharge remains constant.
