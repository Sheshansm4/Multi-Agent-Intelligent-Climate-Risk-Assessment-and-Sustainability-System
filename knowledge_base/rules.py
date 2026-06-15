# -----------------------------------------------------------------------------
# MAICRAS-India  |  knowledge_base/rules.py
#
# Digital Policy Manual - Official CPCB Guidelines & Standards
# Used by Agents to generate "Intelligent Recommendations"
# -----------------------------------------------------------------------------

# -- 1. Air Quality Index (AQI) Health Advisories -----------------------------
# Source: CPCB National Air Quality Index Guidelines
AQI_ADVISORIES = {
    "Good": {
        "range": (0, 50),
        "impact": "Minimal impact.",
        "action": "Enjoy outdoor activities. No special precautions needed."
    },
    "Satisfactory": {
        "range": (51, 100),
        "impact": "May cause minor breathing discomfort to sensitive people.",
        "action": "Sensitive people should consider reducing prolonged outdoor exertion."
    },
    "Moderate": {
        "range": (101, 200),
        "impact": "May cause breathing discomfort to people with lungs, asthma, and heart diseases.",
        "action": "People with respiratory or heart conditions should limit outdoor exertion."
    },
    "Poor": {
        "range": (201, 300),
        "impact": "May cause breathing discomfort to most people on prolonged exposure.",
        "action": "Avoid prolonged or heavy outdoor exertion. Use masks if necessary."
    },
    "Very Poor": {
        "range": (301, 400),
        "impact": "May cause respiratory illness to the people on prolonged exposure.",
        "action": "Avoid outdoor morning/evening walks. Use N95 masks. Protect children and elderly."
    },
    "Severe": {
        "range": (401, 500),
        "impact": "Affects healthy people and seriously impacts those with existing diseases.",
        "action": "Remain indoors. Avoid all physical activity outdoors. Use air purifiers if possible."
    }
}

# -- 2. Water Quality Criteria (Designated Best Use) --------------------------
# Source: CPCB Water Quality Criteria (Class A-E)
WATER_QUALITY_CLASSES = {
    "Class A": {
        "use": "Drinking Water Source without conventional treatment",
        "limits": {"do": 6.0, "bod": 2.0, "ph": (6.5, 8.5), "coliform": 50}
    },
    "Class B": {
        "use": "Outdoor Bathing (Organized)",
        "limits": {"do": 5.0, "bod": 3.0, "ph": (6.5, 8.5), "coliform": 500}
    },
    "Class C": {
        "use": "Drinking Water Source after conventional treatment",
        "limits": {"do": 4.0, "bod": 3.0, "ph": (6.0, 9.0), "coliform": 5000}
    },
    "Class D": {
        "use": "Propagation of Wildlife and Fisheries",
        "limits": {"do": 4.0, "ph": (6.5, 8.5), "free_ammonia": 1.2}
    },
    "Class E": {
        "use": "Irrigation, Industrial Cooling, Waste Disposal",
        "limits": {"ph": (6.0, 8.5), "conductivity": 2250}
    }
}

# -- 3. National Ambient Air Quality Standards (NAAQS 2009) --------------------
# Legal limits for annual and 24-hour averages (ug/m3)
NAAQS_STANDARDS = {
    "pm25": {"annual": 40, "24hr": 60},
    "pm10": {"annual": 60, "24hr": 100},
    "no2":  {"annual": 40, "24hr": 80},
    "so2":  {"annual": 50, "24hr": 80},
    "o3":   {"8hr": 100, "1hr": 180},
    "co":   {"8hr": 2, "1hr": 4} # mg/m3
}

def get_recommendation(aqi_category: str) -> str:
    """Helper to get the official CPCB health recommendation for an AQI category."""
    return AQI_ADVISORIES.get(aqi_category, {}).get("action", "No recommendation available.")

def check_water_violation(readings: dict, target_class: str = "Class B") -> list:
    """Check water readings against a specific CPCB Class and return violations."""
    violations = []
    limits = WATER_QUALITY_CLASSES.get(target_class, {}).get("limits", {})
    
    # Check DO (Should be higher than limit)
    if "do" in readings and "do" in limits:
        if readings["do"] < limits["do"]:
            violations.append(f"DO below {limits['do']} mg/L (Critical for aquatic life)")
            
    # Check BOD (Should be lower than limit)
    if "bod" in readings and "bod" in limits:
        if readings["bod"] > limits["bod"]:
            violations.append(f"BOD above {limits['bod']} mg/L (Organic pollution detected)")

    return violations
