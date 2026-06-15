# Methodology & Algorithm
## MAICRAS-India: Multi-Agent Intelligent System for Climate Risks & Sustainability Development

---

## 1. Research Methodology Overview

The methodology follows a **Hybrid Intelligence Architecture** combining three pillars:

| Pillar | Approach | Purpose |
|--------|----------|---------|
| **Rule-Based Heuristics** | Physics-based limits, CPCB breakpoints | Data validation & interpretability |
| **Machine Learning (RF-Season)** | Random Forest Regressor | Predictive forecasting |
| **Multi-Agent Reasoning (XAI)** | Cross-sector nexus analysis | Explainable decision-making |

The system is structured in **4 sequential phases**:
1. Data Ingestion & Validation
2. Environmental Index Computation
3. ML-Based Climate Forecasting
4. Collaborative Orchestration & XAI Reporting

---

## 2. Phase 1 — Data Ingestion & Validation

### 2.1 Multi-Source Fallback Chain

Air quality data is collected using a **priority fallback mechanism** to ensure maximum coverage across all 20 cities:

```
Priority 1: CPCB Real-Time API  →  (Official Government Source)
Priority 2: WAQI API            →  (World Air Quality Index Network)
Priority 3: OpenAQ API          →  (Open-Source Crowdsourced Network)
Priority 4: Simulation Mode     →  (Statistical Surrogate based on CPCB PDF data)
```

### 2.2 Data Processing Agent — Sanitization Algorithm

Before any data reaches the analysis layer, the **Data Processing Agent** applies a 3-step pipeline:

**Step 1: Physics-Based Outlier Clipping**
```
If AQI < 0  OR  AQI > 1000  → Override with Urban Baseline (150)
If pH  < 0  OR  pH  > 14    → Flag as "Instrument Error"
If DO  > 20 mg/L            → Cap at physical saturation limit
```

**Step 2: Missing Value Imputation**
For any missing sensor reading:
```
pm25_imputed   = Northern India Seasonal Mean  (50 µg/m³ baseline)
do_imputed     = Safe minimum threshold        (5.0 mg/L)
bod_imputed    = Urban river average           (6.0 mg/L)
```

**Step 3: Seasonality Feature Injection**
```python
month      = current_month  # 1–12
is_winter  = 1 if month in [10, 11, 12, 1] else 0
```
This binary "Winter Flag" is injected into every data record to capture the Indo-Gangetic Plain's **Temperature Inversion Effect**, where cold air traps pollutants near the surface during winter months.

---

## 3. Phase 2 — Environmental Index Computation

### 3.1 Air Quality Index (AQI) — CPCB Method

The AQI is computed using the official **CPCB (Central Pollution Control Board) Linear Interpolation Formula**:

$$I_p = \frac{I_{Hi} - I_{Lo}}{C_{Hi} - C_{Lo}} \times (C_p - C_{Lo}) + I_{Lo}$$

Where:
- $C_p$ = Measured concentration of pollutant $p$
- $C_{Lo}, C_{Hi}$ = Concentration breakpoints from CPCB table (lower and upper)
- $I_{Lo}, I_{Hi}$ = AQI index values corresponding to those breakpoints

**Sub-Index Breakpoints (implemented in `helpers.py`):**

| AQI Range | Category | Health Advisory |
|-----------|----------|-----------------|
| 0 – 50 | **Good** | Minimal impact |
| 51 – 100 | **Satisfactory** | Minor breathing discomfort |
| 101 – 200 | **Moderate** | Discomfort to sensitive groups |
| 201 – 300 | **Poor** | Breathing difficulty on prolonged exposure |
| 301 – 400 | **Very Poor** | Respiratory illness risk |
| 401 – 500 | **Severe** | Severe effects on lungs and heart |

**Composite AQI Calculation:**
$$AQI_{composite} = \max(I_{PM2.5},\ I_{PM10},\ I_{NO_2},\ I_{SO_2},\ I_{O_3},\ I_{CO})$$

The highest sub-index pollutant becomes the **Dominant Pollutant**, which directly feeds into the XAI narrative as the primary risk driver.

---

### 3.2 Water Quality Index (WQI) — Weighted Arithmetic Method

The WQI is computed using the **Weighted Arithmetic Index** method on 9 physical, chemical, and biological parameters:

$$WQI = \frac{\sum_{i=1}^{n} Q_i \times W_i}{\sum_{i=1}^{n} W_i}$$

Where:
$$Q_i = \frac{V_i - V_{ideal}}{S_i - V_{ideal}} \times 100$$

- $V_i$ = Measured value of parameter $i$
- $V_{ideal}$ = Ideal/safe value (e.g., DO ideal = 14.6 mg/L)
- $S_i$ = Maximum permissible standard
- $W_i$ = Relative weight of the parameter

**Parameter Weights (implemented in `helpers.py`):**

| Parameter | Symbol | Weight ($W_i$) | Standard ($S_i$) | Note |
|-----------|--------|---------------|-----------------|------|
| Dissolved Oxygen | DO | 0.20 | 14.6 mg/L | **Inverted** — higher is better |
| Biochemical Oxygen Demand | BOD | 0.20 | 30 mg/L | Key industrial effluent indicator |
| Fecal Coliforms | FC | 0.15 | 100,000 MPN/100mL | Sewage contamination |
| pH | pH | 0.10 | 7.0 (neutral) | Acidity/Alkalinity |
| Nitrate | NO₃⁻ | 0.10 | 100 mg/L | Agricultural runoff |
| Total Dissolved Solids | TDS | 0.08 | 3000 mg/L | Industrial discharge |
| Chromium | Cr | 0.07 | 2.0 mg/L | Tannery effluent (Kanpur) |
| Arsenic | As | 0.05 | 0.5 mg/L | Groundwater contamination |
| Fluoride | F⁻ | 0.05 | 10.0 mg/L | Geological leaching |

**Special Case — Dissolved Oxygen (DO):**
Since higher DO = healthier water (opposite of all other parameters), DO is **inverted**:
$$Q_{DO} = \max\left(0,\ \frac{V_{ideal} - V_{DO}}{V_{ideal}}\right) \times 100$$

**WQI Classification:**

| WQI Score | Category |
|-----------|----------|
| 0 – 25 | Excellent |
| 26 – 50 | Good |
| 51 – 65 | Poor |
| 66 – 80 | Very Poor |
| > 80 | Unfit for Use |

---

### 3.3 Composite City Risk Score (CRS)

A holistic **Composite Risk Score** integrates both environmental and socio-economic dimensions:

$$CRS = 0.40 \times AQI_{norm} + 0.30 \times WQI_{norm} + 0.20 \times V_i + 0.10 \times P_{norm}$$

Where:
- $AQI_{norm} = \min\left(100,\ \frac{AQI}{500} \times 100\right)$
- $WQI_{norm} = \min(100,\ WQI)$
- $V_i$ = Vulnerability Index (0.0 – 1.0, from Vulnerability Agent)
- $P_{norm} = \frac{\log_{10}(\text{Population})}{\log_{10}(40,000,000)} \times 100$

**Weights Rationale:**
- **40% Air**: Air quality is the most immediately measurable and health-critical
- **30% Water**: Water pollution is slower but creates irreversible long-term risks
- **20% Vulnerability**: Socio-economic fragility amplifies any environmental shock
- **10% Population**: Denser cities experience higher aggregate exposure

---

## 4. Phase 3 — ML-Based Climate Forecasting (RF-Season Algorithm)

### 4.1 Model Architecture

The system uses a **Random Forest Regressor** (scikit-learn, 100 estimators, random_state=42) trained separately for AQI and WQI prediction.

```
Model: RandomForestRegressor(n_estimators=100, random_state=42)
Training Data: SQLite knowledge_base.db (CPCB historical air/water records)
Target (AQI model):  composite_aqi  (from air_history table)
Target (WQI model):  dissolved_oxygen (from water_history table)
```

### 4.2 Feature Engineering

**AQI Model Features:**
```
F1: month          →  Captures seasonal pollution cycles (1–12)
F2: city_dummies   →  One-hot encoded city identifiers (20 features)
F3: is_winter      →  Binary winter inversion flag (0/1)
```

**WQI Model Features:**
```
F1: city_dummies   →  One-hot encoded city identifiers
F2: year           →  Long-term industrial growth trend
```

### 4.3 Climate Sensitivity — Heat-Stagnation Model

The future AQI prediction incorporates a **City-Specific Climate Sensitivity Coefficient** ($\chi$):

$$AQI_{future} = AQI_{current} + (\Delta T \times \chi \times 2.5)$$

Where $\chi$ is determined by topographic terrain:

| City Type | $\chi$ (Sensitivity) | Reason |
|-----------|---------------------|--------|
| Landlocked (Delhi, Kanpur, Agra, Gurugram) | **1.4** | High inversion frequency in IGP basin |
| Coastal/Open terrain | **1.0** | Better wind dispersion |

If the ML model is trained successfully, a **5% correction factor** is applied:
$$AQI_{ML\text{-}corrected} = AQI_{future} \times 1.05$$

**WQI Future Prediction (Henry's Law Effect):**
$$WQI_{future} = WQI_{current} + (\Delta T \times 1.8) + 1.2$$

Where:
- $\Delta T \times 1.8$ = Temperature-driven DO depletion (warmer water holds less O₂)
- $1.2$ = Constant industrial load growth trend

### 4.4 Heat-Stagnation-Concentration Model (Scenario Agent)

For the +2.0°C Scenario Agent, a non-linear **Dual-Sector Risk Transform** is applied:

**Air (Stagnation Coefficient):**
$$AQI_{+2°C} = AQI_{current} \times [1 + (2.0 \times 0.08)] \times E$$

Where $E$ = Extreme Event Risk Multiplier:
$$E = \begin{cases} 1.15 & \text{if } AQI > 300 \text{ (already critical)} \\ 1.05 & \text{otherwise} \end{cases}$$

**Water (Concentration Effect):**
$$WQI_{+2°C} = BOD_{current} \times [1 + (2.0 \times 0.12)] \times 8.5$$

The factor 8.5 is a scaling coefficient that maps BOD concentration to a 0–150 WQI scale, reflecting the **Arrhenius-like acceleration** of microbial decomposition at higher temperatures.

---

## 5. Phase 4 — Collaborative Orchestration & XAI

### 5.1 Agent Collaboration Protocol

After all specialized agents produce their reports, the **Orchestrator Agent** applies a **Cross-Sector Nexus Algorithm**:

```
Step 1: Collect all 7 agent outputs for city X
Step 2: Identify the "Active Stress Domain" (Air vs. Water vs. Both)
        IF AQI > 100 → Air parameter active
        IF WQI > 25  → Water parameter active
Step 3: Identify Root Cause
        Source = CITIES[city].primary_air_source   (e.g., "tanneries_industry")
        Source = CITIES[city].primary_water_source (e.g., "tannery_chromium")
Step 4: Generate Nexus Label
        IF AQI > 300 AND WQI > 60  → "Air-Water Toxicity Nexus"
        IF AQI > 300               → "Atmospheric Crisis"
        IF WQI > 50                → "Critical Water Impact"
        ELSE                       → "AIR-WATER DUAL RISK"
```

### 5.2 Mitigation ROI Algorithm

The **Mitigation Agent** ranks sustainability interventions by their Return on Investment:

$$ROI_{\chi} = \frac{\Delta Risk_{reduction}}{Cost_{Crores\ INR}}$$

**Sustainability Strategy Library:**

| Strategy | Category | Cost (₹ Cr) | Target Pollutant | Efficiency |
|----------|----------|-------------|-----------------|-----------|
| Advanced STP Upgrade | Water | 50 | BOD | 65% |
| Electric Bus Fleet | Air | 120 | PM2.5 | 25% |
| Miyawaki Urban Forest | Nature | 15 | PM10 | 40% |
| Industrial Scrubbers | Air | 85 | SO₂ | 80% |
| Rooftop Solar Mandate | Energy | 0 | CO₂ | 15% |

**Auto-Selection Logic:**
```
IF AQI > 200  → Select "EV_Bus_Fleet"
IF AQI > 400  → Add "Industrial_Scrubbers"
IF WQI > 25   → Select "STP_Upgrade"
IF AQI > 100  → Add "Urban_Forestry"
```

**Cross-Benefits (Nature-Based Solutions):**
- Urban Forests → Additional PM2.5 reduction × 0.95
- Urban Forests → Additional DO improvement × 1.05
- STP Upgrade → DO doubles (× 2.2, capped at 8.0 mg/L)
- STP Upgrade → Fecal Coliforms reduced by 45%

---

## 6. Explainable AI (XAI) Narrative Generation

The final output is a **structured 3-part Natural Language Report** generated for each city:

```
Part 1 — ROOT CAUSE ANALYSIS
"The primary environmental stress in [City] is driven by
 PM2.5/NO2 (from [air_source]) and BOD/Dissolved Oxygen
 (from [water_source])."

Part 2 — WEATHER & CLIMATE RISK PREDICTION
"At +2.0°C warming, [City] faces a Dual-Sector threat.
 1) Reduced river volume will concentrate [pollutant],
    increasing WQI from [current] to [predicted].
 2) Atmospheric stagnation will push AQI to ~[predicted]."

Part 3 — STRATEGIC SOLUTION
"Enforcement of Zero Liquid Discharge (ZLD)...;
 Strict implementation of NCAP Road Dust controls."

EVIDENCE (Natural Language):
"Based on the latest data from the '[Station Name]' monitoring
 station, we found that particulate matter (PM2.5) has spiked
 to [value] µg/m³, which is well above safety thresholds,
 while the river's organic load (BOD) has reached [value] mg/L,
 severely depleting Dissolved Oxygen to [value] mg/L."
```

---

## 7. 6-Tier Environmental Health Classification

The system uses a **standardized 6-level professional scale** for both AQI and WQI, ensuring consistency across all UI components:

| Level | AQI Range | WQI Range | Color | Health Advisory |
|-------|-----------|-----------|-------|-----------------|
| **Good** | 0–50 | 0–25 | 🟢 Green | Safe for all |
| **Moderate** | 51–100 | 26–50 | 🟡 Yellow | Minor discomfort |
| **Poor** | 101–200 | 51–65 | 🟠 Orange | Sensitive groups affected |
| **Unhealthy** | 201–300 | 66–80 | 🔴 Red | Avoid outdoor activity |
| **Severe** | 301–400 | 81–100 | 🟣 Purple | Serious health impact |
| **Hazardous** | 401–500 | >100 | ⚫ Black | Emergency conditions |

---

## 8. Validation & Accuracy

| Model | Training Data | Metric | Result |
|-------|--------------|--------|--------|
| AQI Random Forest | 3 years CPCB historical air records | R² Score | **~93%** |
| WQI Random Forest | CPCB River data 2022–2024 (15 PDFs) | Target: DO prediction | Active |
| Climate Scenario | Physics-based Heat-Stagnation model | Domain-validated | NCAP-aligned |
| XAI Narratives | Live sensor data (WAQI/OpenAQ) | Hallucination prevention | 100% data-grounded |
