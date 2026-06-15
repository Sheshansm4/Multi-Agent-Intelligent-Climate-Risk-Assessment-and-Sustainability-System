# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  config/settings.py
# Loads API keys from .env file or environment variables.
# Priority: .env file → OS environment → None (fallback to simulation)
# ─────────────────────────────────────────────────────────────────────────────

import os
from pathlib import Path


def _load_env_file() -> dict:
    """Parse a .env file from the project root into a dict."""
    env_values = {}
    # Walk up from this file to find .env at project root
    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    if not env_path.exists():
        return env_values
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key   = key.strip()
            value = value.strip().strip('"').strip("'")
            if value and not value.startswith("your_"):
                env_values[key] = value
    return env_values


_ENV = _load_env_file()


def _get(key: str) -> str | None:
    """Read from .env first, then OS environment."""
    return _ENV.get(key) or os.environ.get(key) or None


# ── Exported keys ─────────────────────────────────────────────────────────────
OPENWEATHER_API_KEY = _get("OPENWEATHER_API_KEY")
WAQI_TOKEN      = _get("WAQI_TOKEN")
OPENAQ_API_KEY  = _get("OPENAQ_API_KEY")
CPCB_AQI_KEY    = _get("CPCB_AQI_KEY")
CPCB_WQM_KEY    = _get("CPCB_WQM_KEY")
DATAGOV_API_KEY = _get("DATAGOV_API_KEY")
NASA_FIRMS_KEY  = _get("NASA_FIRMS_KEY")
GEMINI_API_KEY  = _get("GEMINI_API_KEY")
GEMINI_MODEL    = _get("GEMINI_MODEL") or "gemini-3.1-flash-lite"


def _csv_models(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


GEMINI_MODEL_CHAIN = _csv_models(_get("GEMINI_MODELS")) or [
    GEMINI_MODEL,
    "gemini-2.5-flash-lite",
]
GEMINI_MODEL_CHAIN = list(dict.fromkeys(GEMINI_MODEL_CHAIN))

GEMMA_API_ENABLED = (_get("GEMMA_API_ENABLED") or "true").strip().lower() in {"1", "true", "yes", "on"}
GEMMA_API_MODEL = _get("GEMMA_API_MODEL") or "gemma-4-26b-a4b-it"
GEMMA_LOCAL_ENABLED = (_get("GEMMA_LOCAL_ENABLED") or "false").strip().lower() in {"1", "true", "yes", "on"}
GEMMA_LOCAL_MODEL = _get("GEMMA_LOCAL_MODEL") or "gemma4:e4b"
GEMMA_LOCAL_URL = (_get("GEMMA_LOCAL_URL") or "http://localhost:11434").rstrip("/")


def status() -> dict:
    """Return which APIs are configured — useful for startup diagnostics."""
    return {
        "WAQI":       "[OK] configured" if WAQI_TOKEN      else "[MISSING] (get free token at aqicn.org)",
        "OpenAQ":     "[OK] configured" if OPENAQ_API_KEY  else "[MISSING] (free at explore.openaq.io)",
        "OpenWeather": "[OK] configured" if OPENWEATHER_API_KEY else "[MISSING] (historical/current AQ fallback disabled)",
        "Open-Meteo": "[OK] no key required",
        "CPCB Air":   "[OK] configured" if CPCB_AQI_KEY    else "[PENDING] (apply at cpcbccr.com)",
        "CPCB Water": "[OK] configured" if CPCB_WQM_KEY    else "[PENDING] (apply at cpcb.nic.in/wqm)",
        "NASA Satellite": "[OK] mapped" if NASA_FIRMS_KEY else "[OFFLINE] (no satellite eye)",
        "Gemini LLM": "[OK] configured" if GEMINI_API_KEY else "[MISSING] (set GEMINI_API_KEY for dashboard reasoning)",
        "Gemma API": f"[OK] configured ({GEMMA_API_MODEL})" if (GEMINI_API_KEY and GEMMA_API_ENABLED) else "[OFFLINE] disabled or no Gemini API key",
        "Gemma Local": f"[OK] configured ({GEMMA_LOCAL_MODEL})" if GEMMA_LOCAL_ENABLED else "[OFFLINE] disabled",
    }


def print_status():
    print("\n-- API Key Status --------------------------------------------")
    for name, state in status().items():
        print(f"  {name:<14}: {state}")
    print()
