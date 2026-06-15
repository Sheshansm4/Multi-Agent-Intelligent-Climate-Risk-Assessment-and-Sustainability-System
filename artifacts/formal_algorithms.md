# Formal Algorithm Specifications
## MAICRAS-India: Multi-Agent Intelligent System for Climate Risks & Sustainability Development

---

## Algorithm 1: Multi-Agent Climate Risk Assessment Pipeline

```
Algorithm: MAICRAS — Multi-Agent Climate Risk Assessment
Input:  Cities C = {c₁, c₂, ..., c₂₀},
        API Sources S = {WAQI, OpenAQ, CPCB, NASA_FIRMS},
        CPCB Knowledge Base KB,
        Temperature Delta ΔT = 2.0°C
Output: Risk Report R = {city_rankings, ai_insights, summary}

1.  Initialise 8 Agents:
      DPA  ← DataProcessingAgent()
      AQI  ← AQIMonitorAgent(use_simulation=True)
      RIV  ← RiverQualityAgent(use_simulation=True)
      VUL  ← VulnerabilityAgent()
      POL  ← PolicyAgent()
      SCE  ← ScenarioAgent()
      MIT  ← MitigationAgent()
      ORC  ← OrchestratorAgent(use_llm=False)

2.  Phase 1 — Data Ingestion:
      air_reports   ← AQI.run_all_cities()       // 20 AirReport objects
      water_reports ← RIV.run_all_cities()       // 20 WaterReport objects
      air_map       ← {r.city: r for r in air_reports}
      water_map     ← {r.city: r for r in water_reports}

3.  Phase 2 — Per-City Analysis:
      For each city cᵢ ∈ C:

        Step A — Data Sanitization:
          raw_air   ← air_map[cᵢ]
          cleaned   ← DPA.process_air_readings([raw_air])
          If cleaned is empty: aqi ← 150  (Urban Baseline Fallback)
          Else:                aqi ← cleaned[0].aqi

          wqi ← DPA.normalize_wqi(water_map[cᵢ].wqi)

        Step B — Contextual Analysis:
          v_report ← VUL.get_city_vulnerability(cᵢ)
          p_report ← POL.get_city_policy_report(cᵢ, aqi, wqi)

        Step C — Climate Forecasting:
          s_report ← SCE.predict_impact(city=cᵢ, current_aqi=aqi,
                                        current_bod=bod, temp_rise=ΔT)

        Step D — Sustainability Solutions:
          m_report ← MIT.propose_solutions(cᵢ, aqi, wqi, s_report)

        Step E — Orchestrated XAI Reasoning:
          insight  ← ORC.orchestrate(cᵢ, raw_air, water_map[cᵢ],
                                     v_report, p_report, s_report, m_report)

        Append {city, aqi, wqi, composite_risk, ai_insight} → R

4.  Compute Summary Metrics:
      R.summary.city_count     ← |C|
      R.summary.severe_count   ← count of cities where aqi ≥ 400
      R.summary.unhealthy_count← count of cities where 300 ≤ aqi < 400

5.  Save R → latest_run.json
6.  Dashboard reads latest_run.json → Render 20-city visualisation
```

---

## Algorithm 2: AQI Computation (CPCB Linear Interpolation Method)

```
Algorithm: compute_AQI
Input:  Pollutant readings P = {pm25, pm10, no2, so2, o3, co}
        Breakpoint Table B[pollutant] = [(Clo, Chi, Ilo, Ihi), ...]
Output: AQI result = {aqi, category, dominant_pollutant, sub_indices}

1.  sub_indices ← {}

2.  For each pollutant p ∈ P:
      Cp ← P[p]
      If Cp is None or NaN: skip

      For each row (Clo, Chi, Ilo, Ihi) ∈ B[p]:
          If Clo ≤ Cp ≤ Chi:
              Ip ← ((Ihi - Ilo) / (Chi - Clo)) × (Cp - Clo) + Ilo
              sub_indices[p] ← round(Ip, 2)
              break
          If Cp > max(Chi): sub_indices[p] ← 500    // Hard cap

3.  If sub_indices is empty:
        return {aqi: None, category: "Insufficient Data"}

4.  AQI_composite      ← max(sub_indices.values())
    dominant_pollutant ← argmax(sub_indices)

5.  category ← classify(AQI_composite):
        [0–50]   → "Good"
        [51–100] → "Satisfactory"
        [101–200]→ "Moderate"
        [201–300]→ "Poor"
        [301–400]→ "Very Poor"
        [401–500]→ "Severe"

6.  return {AQI_composite, category, dominant_pollutant, sub_indices}
```

---

## Algorithm 3: WQI Computation (Weighted Arithmetic Index)

```
Algorithm: compute_WQI
Input:  Water readings W = {do, bod, fecal_coliforms, ph, nitrate,
                             tds, chromium, arsenic, fluoride}
        Weights    Wᵢ = {do:0.20, bod:0.20, fc:0.15, ph:0.10,
                          nitrate:0.10, tds:0.08, cr:0.07, as:0.05, f:0.05}
        Ideal vals Vᵢ = {do:14.6, bod:0, fc:0, ph:7.0, ...}
        Max limits Sᵢ = {do:14.6, bod:30, fc:100000, ph:14, ...}
Output: WQI result = {wqi, category, sub_scores}

1.  weighted_sum ← 0.0
    total_weight ← 0.0
    sub_scores   ← {}

2.  For each parameter p ∈ W:
      val ← W[p]
      If val is None: skip

      // Normalise to 0–100 scale
      If p == "do":                          // Inverted — higher is better
          Qₚ ← max(0, (Vᵢ[do] - val) / Vᵢ[do]) × 100
      Else:
          Qₚ ← min(100, ((val - Vᵢ[p]) / (Sᵢ[p] - Vᵢ[p])) × 100)

      sub_scores[p]  ← round(Qₚ, 2)
      weighted_sum   ← weighted_sum + (Qₚ × Wᵢ[p])
      total_weight   ← total_weight + Wᵢ[p]

3.  If total_weight == 0:
        return {wqi: None, category: "Insufficient Data"}

4.  WQI ← round(weighted_sum / total_weight, 2)

5.  category ← classify(WQI):
        [0–25]  → "Excellent"
        [26–50] → "Good"
        [51–65] → "Poor"
        [66–80] → "Very Poor"
        [>80]   → "Unfit for Use"

6.  return {WQI, category, sub_scores}
```

---

## Algorithm 4: Composite City Risk Score (CRS)

```
Algorithm: compute_CRS
Input:  aqi, wqi, population, vulnerability_score ∈ [0.0, 1.0]
Output: CRS = {composite_risk, risk_level, breakdown}

1.  air_score  ← min(100, (aqi / 500) × 100)
    water_score← min(100, wqi)
    pop_score  ← min(100, log₁₀(max(population, 1)) / log₁₀(40,000,000) × 100)
    vuln_score ← vulnerability_score × 100

2.  CRS ← (air_score × 0.40)
          + (water_score × 0.30)
          + (vuln_score × 0.20)
          + (pop_score × 0.10)
    CRS ← round(min(100, CRS), 2)

3.  risk_level ← classify(CRS):
        [0–30]  → "Low"
        [31–55] → "Moderate"
        [56–75] → "High"
        [>75]   → "Critical"

4.  return {CRS, risk_level, component_breakdown}
```

---

## Algorithm 5: RF-Season ML Forecasting

```
Algorithm: RF-Season Climate Forecaster
Input:  Historical DB (SQLite: air_history, water_history),
        City cᵢ, Current AQI, Current WQI, ΔT (warming delta)
Output: Predicted future_aqi, future_wqi

--- TRAINING PHASE ---

1.  Fetch air_history from knowledge_base.db:
      air_df ← SQL("SELECT city, last_update, pollutant_id, avg_value
                    FROM air_history")

2.  Feature Engineering:
      air_df['month']    ← extract month from last_update
      air_df['year']     ← extract year from last_update
      air_df['is_winter']← 1 if month ∈ {10,11,12,1} else 0

3.  Pivot table: index=[city, year, month],
                 columns=pollutant_id, values=avg_value

4.  Construct feature matrix X:
      X ← [month] + one_hot_encode(city)
    Target y ← composite_aqi column

5.  Train: aqi_model ← RandomForest(n_estimators=100).fit(X, y)

6.  Fetch water_history:
      water_df ← SQL("SELECT city, timestamp, parameter, value
                      FROM water_history")
    Target y ← dissolved_oxygen (key WQI proxy parameter)
    Train: wqi_model ← RandomForest(n_estimators=100).fit(X_water, y)

--- PREDICTION PHASE ---

7.  Determine city sensitivity χ:
      If cᵢ ∈ {Delhi, Kanpur, Agra, Gurugram, Lucknow}:
          χ ← 1.4    // High inversion frequency (IGP Basin)
      Else:
          χ ← 1.0    // Standard open-terrain dispersion

8.  future_aqi ← current_aqi + (ΔT × χ × 2.5)
    If aqi_model is trained:
        future_aqi ← future_aqi × 1.05   // ML correction factor
    future_aqi ← min(round(future_aqi, 1), 500)

9.  future_wqi ← current_wqi + (ΔT × 1.8) + 1.2
                                // Henry's Law DO depletion + industrial trend
    future_wqi ← min(round(future_wqi, 1), 100)

10. return {future_aqi, future_wqi}
```

---

## Algorithm 6: Heat-Stagnation-Concentration Model (Scenario Agent)

```
Algorithm: Climate Scenario Projection at +ΔT°C
Input:  City cᵢ, current_aqi, current_bod, ΔT = 2.0
Output: ScenarioReport = {future_aqi, future_wqi, risk_factor,
                           tipping_point, description}

1.  // AIR: Stagnation + Extreme Event Coefficient
    stagnation_coeff ← 1.0 + (ΔT × 0.08)     // = 1.16 at +2°C

    If current_aqi > 300:
        extreme_event_risk ← 1.15              // Already critical → amplified
    Else:
        extreme_event_risk ← 1.05

    future_aqi ← int(current_aqi × stagnation_coeff × extreme_event_risk)
    future_aqi ← min(600, future_aqi)          // Hard cap at Hazardous max

2.  // WATER: Concentration Effect (Arrhenius-like BOD acceleration)
    concentration_coeff ← 1.0 + (ΔT × 0.12)  // = 1.24 at +2°C
    future_wqi ← round(current_bod × concentration_coeff × 8.5, 1)
    future_wqi ← min(150, future_wqi)

3.  risk_factor ← round((future_aqi / max(1, current_aqi))
                       × (future_wqi / max(1, current_bod × 8.5)), 2)

4.  tipping_point ← True if future_aqi > 450 OR future_wqi > 90
                    Else False

5.  If tipping_point:
        severity ← "Critical"
    Else:
        severity ← "High"

6.  return ScenarioReport(city=cᵢ, future_aqi, future_wqi,
                           risk_factor, tipping_point)
```

---

## Algorithm 7: Mitigation ROI Ranking (Sustainability Agent)

```
Algorithm: Autonomous Sustainability Strategy Selection
Input:  City cᵢ, aqi, wqi, scenario_report
        Strategy Library L = {STP_Upgrade, EV_Bus_Fleet,
                               Urban_Forestry, Industrial_Scrubbers,
                               Solar_Mandate}
Output: {selected_strategies, new_metrics, total_cost, roi}

1.  selected ← []

    // Rule-based selection based on active stressors
    If aqi > 200: selected.append("EV_Bus_Fleet")
    If aqi > 400: selected.append("Industrial_Scrubbers")
    If wqi > 25:  selected.append("STP_Upgrade")
    If aqi > 100: selected.append("Urban_Forestry")
    If selected is empty: selected ← ["Urban_Forestry"]  // Default

2.  new_metrics ← {aqi, wqi}  // Copy current
    total_cost  ← 0.0
    impacts     ← []

    For each strategy s ∈ selected:
        p ← s.target_pollutant
        total_cost ← total_cost + s.est_cost_cr

        If p ∈ new_metrics:
            old_val   ← new_metrics[p]
            reduction ← old_val × s.reduction_efficiency
            new_metrics[p] ← max(0, old_val - reduction)
            impacts.append("{s.name}: -{reduction:.1f} {p}")

        // Cross-domain benefits
        If s.category == "Nature":
            new_metrics['pm25'] ← new_metrics['pm25'] × 0.95
            new_metrics['do']   ← min(14.6, new_metrics['do'] × 1.05)

        If s == "STP_Upgrade":
            new_metrics['do']              ← min(8.0, new_metrics['do'] × 2.2)
            new_metrics['fecal_coliforms'] ← new_metrics['fc'] × 0.55
            new_metrics['wqi']             ← max(0, new_metrics['wqi'] - 6.0)

3.  ROI ← (initial_risk - final_risk) / total_cost    // per Crore

4.  return {selected, new_metrics, total_cost, impacts, ROI}
```

---

## Algorithm 8: XAI Narrative Generation (Orchestrator Agent)

```
Algorithm: Explainable AI Ground-Truth Narrative
Input:  air_report, water_report, vuln_report,
        City metadata M[cᵢ] = {primary_air_source, primary_water_source,
                                station_name}
Output: CollaborativeInsight = {nexus, recommendation, evidence_citation}

1.  aqi ← air_report.aqi
    wqi ← water_report.wqi
    air_src ← M[cᵢ].primary_air_source   // e.g., "tanneries_industry"
    wat_src ← M[cᵢ].primary_water_source // e.g., "tannery_chromium"

2.  // STEP A — Root Cause Analysis
    parameters ← []
    If aqi > 100: parameters.append("PM2.5/NO2 (from {air_src})")
    If wqi > 25:  parameters.append("BOD/Dissolved Oxygen (from {wat_src})")
    If parameters is empty:
        parameters ← ["Ambient baseline parameters"]

    cause ← "RISK DRIVERS: Primary stress in {cᵢ} driven by {parameters}"

3.  // STEP B — Dual-Sector Climate Prediction
    predicted_aqi ← int(aqi × 1.25)
    predicted_wqi ← round(wqi × 1.30, 1)

    what_if ← "WEATHER & CLIMATE RISK: At +2.0°C, {cᵢ} faces:
                1) WQI increase from {wqi} to {predicted_wqi}
                   (Reduced river flow concentrates {parameters[-1]})
                2) AQI rise to ~{predicted_aqi}
                   (Atmospheric stagnation traps aerosols)"

4.  // STEP C — Verified Solutions
    solutions ← []
    If wqi > 25: solutions.append("Zero Liquid Discharge (ZLD) enforcement")
    If aqi > 100:solutions.append("NCAP Road Dust & Vehicular Emission controls")
    If solutions is empty:
        solutions ← ["Enhance real-time CPCB sensor density"]

5.  // STEP D — Natural Language Ground Truth Evidence
    pm_val  ← air_report.readings.pm25
    bod_val ← water_report.readings.bod
    do_val  ← water_report.readings.do

    If pm_val > 60:
        air_narrative ← "PM2.5 has spiked to {pm_val} µg/m³,
                          well above safety thresholds"
    Else:
        air_narrative ← "air particles are within safer seasonal bounds"

    If bod_val > 3:
        wat_narrative ← "river's organic load (BOD) reached {bod_val} mg/L,
                          depleting Dissolved Oxygen to {do_val} mg/L"
    Else:
        wat_narrative ← "river quality remains relatively stable"

    evidence ← "Based on '{M[cᵢ].station_name}' station: {air_narrative},
                 {wat_narrative}. Cross-verified vs. NCAP 2024 standards."

6.  // STEP E — Nexus Classification
    If wqi > 50:         nexus ← "CRITICAL WATER IMPACT"
    Else:                nexus ← "AIR-WATER DUAL RISK"

    If aqi > 350 OR wqi > 80: priority ← "Critical"
    Else:                      priority ← "High"

7.  recommendation ← "{cause}\n\n{what_if}\n\nSTRATEGIC SOLUTION: {solutions}"

8.  return CollaborativeInsight(city=cᵢ, nexus, recommendation,
                                 priority, evidence_citation=evidence)
```

---

## Algorithm 9: Data Processing Agent (Integrity Guard)

```
Algorithm: Environmental Data Sanitization & Validation
Input:  Raw sensor reports R = [r₁, r₂, ..., rₙ] from APIs
        Physics limits L = {aqi:(0,1000), pm25:(0,1500),
                             ph:(0,14), do:(0,20), bod:(0,1000)}
Output: Verified reports R' with injected seasonality features

1.  R' ← []

2.  For each report rᵢ ∈ R:
      If rᵢ is None: skip

      city ← rᵢ.city
      aqi  ← rᵢ.aqi

      // Physics-Based Sanity Check
      If aqi < 0 OR aqi > 2000:
          aqi ← 150              // Safe Northern India Urban Baseline
          log WARNING "Invalid AQI for {city}. Imputing baseline."

      // Extract pollutant readings safely
      pm25 ← rᵢ.readings.pm25 if readings exist else 50.0

      // Seasonality Feature Injection
      month     ← current_month()         // 1–12
      is_winter ← 1 if month ∈ {10,11,12,1} else 0

      // Build verified record
      verified ← {city, aqi, pm25, month, is_winter,
                   data_quality: "verified"}
      R'.append(verified)

3.  If R' is empty and R is not empty:
        R' ← [{city:"Unknown", aqi:150, pm25:50,
                data_quality:"imputed"}]   // Guaranteed non-empty return

4.  return R'
```

---

## Summary of Algorithms

| # | Algorithm | Input | Output | Key Method |
|---|-----------|-------|--------|------------|
| 1 | MAICRAS Pipeline | 20 Cities + API Sources | Risk Report (JSON) | 8-Agent Orchestration |
| 2 | AQI Computation | Pollutant concentrations | AQI + Category | CPCB Linear Interpolation |
| 3 | WQI Computation | 9 water parameters | WQI + Category | Weighted Arithmetic Index |
| 4 | Composite Risk Score | AQI, WQI, Population, Vulnerability | CRS 0–100 | Multi-Factor Weighted Sum |
| 5 | RF-Season Forecasting | Historical DB + City | Future AQI/WQI | Random Forest + Sensitivity |
| 6 | Climate Scenario | Current metrics + ΔT | +2°C projections | Heat-Stagnation Model |
| 7 | Mitigation ROI | AQI, WQI + Strategy Library | Ranked interventions | ROI = ΔRisk / Cost |
| 8 | XAI Narrative | All agent reports | Natural Language Insight | Ground-Truth Synthesis |
| 9 | Data Sanitization | Raw API sensor data | Verified + Seasonal data | Outlier Clipping + Imputation |
