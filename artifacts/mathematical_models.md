# 📐 Mathematical Foundations: MAICRAS-India

This document outlines the core algorithms and mathematical models used by the 8-agent pipeline for climate risk assessment.

---

## 1. Water Quality Index (WQI) Formula
The system employs the **Weighted Arithmetic Index** method to calculate river health:

$$WQI = \frac{\sum Q_i W_i}{\sum W_i}$$

Where:
*   $Q_i$ (Quality Rating) $= 100 \times [(V_i - V_{ideal}) / (S_i - V_{ideal})]$
*   $V_i$ is the measured value.
*   $S_i$ is the standard permissible value.
*   $W_i$ is the unit weight ($W_i = K/S_i$).

---

## 2. Mitigation ROI (Return on Investment)
The Sustainability Agent calculates the efficiency of climate interventions using:

$$ROI_{\chi} = \frac{\Delta Risk_{Reduction}}{Cost_{Crores}}$$

*   **Positive ROI**: Indicates a high efficacy-to-cost ratio (e.g., Miyawaki Urban Forests).
*   **Infrastructure ROI**: Larger capital projects (STPs) show lower immediate ROI but higher total Risk reduction.

---

## 3. Climate Synergy Prediction Algorithm
Used by the Scenario Agent to model non-linear risk spikes at $+2.0^\circ C$:

$$Risk_{Total} = \prod_{i=1}^{n} (1 + \sigma_i \Delta T)$$

*   $\sigma_i$ is the sensitivity coefficient of a specific pollutant (PM2.5, Trace Metals) to ambient heat.

---

## 4. Random Forest (RF-Season) Feature Importance
The ML Model weights the following features to reach **93.0% accuracy**:
1.  **Lagged AQI** ($t-1$): 45%
2.  **Winter Flag** (Seasonality): 25%
3.  **Cross-Pollutant (NO2/SO2)**: 15%
4.  **Month Index**: 15%
