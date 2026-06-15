import os
import re
import sqlite3
import sys
from collections import OrderedDict

from langchain_community.vectorstores import Chroma
from langchain_ollama import OllamaEmbeddings, OllamaLLM

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from utils.helpers import get_logger
from utils.helpers import AQI_POLLUTANT_ALIASES

logger = get_logger("Query-Engine")

CHROMA_PATH = os.path.join(os.path.dirname(__file__), "chroma_db")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
EMBED_MODEL = "nomic-embed-text"
LLM_MODEL = "qwen2.5:7b"

TELEMETRY_KEYWORDS = {
    "avg", "average", "mean", "min", "max", "count", "samples", "trend",
    "pm2_5", "pm25", "pm10", "nitrogen_dioxide", "no2",
    "sulphur_dioxide", "so2", "ozone", "o3",
    "carbon_monoxide", "co", "ammonia", "nh3", "pb",
    "do", "bod", "cod", "nitrate", "chromium", "arsenic", "fluoride", "wqi", "aqi"
}
POLICY_KEYWORDS = {"policy", "guideline", "fund", "ncap", "compliance", "mitigation", "recommend"}
AQI_STORAGE_ALIASES = {v: k for k, v in AQI_POLLUTANT_ALIASES.items()}


def _parent_grounded_context(docs) -> str:
    parents = OrderedDict()
    for d in docs:
        md = d.metadata or {}
        pid = md.get("parent_id", f"{md.get('source', 'unknown')}|{md.get('page_number', 'na')}")
        if pid not in parents:
            parents[pid] = {
                "source": md.get("source", "unknown"),
                "page": md.get("page_number", "N/A"),
                "text": md.get("parent_text", d.page_content),
            }
    blocks = []
    for _, p in parents.items():
        blocks.append(f"[SOURCE: {p['source']} | PAGE: {p['page']}]\n{p['text']}")
    return "\n\n".join(blocks)


def _extract_city(query: str) -> str | None:
    # lightweight extraction from known city names in records
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT city FROM air_history UNION SELECT DISTINCT city FROM water_history")
        cities = [r[0] for r in cur.fetchall()]
    ql = query.lower()
    for c in cities:
        if c and c.lower() in ql:
            return c
    return None


def _extract_parameter(query: str) -> str | None:
    ql = query.lower()
    params = [
        "pm2_5", "pm25", "pm10", "nitrogen_dioxide", "no2",
        "sulphur_dioxide", "so2", "ozone", "o3",
        "carbon_monoxide", "co", "ammonia", "nh3",
        "pb", "do", "bod", "cod", "nitrate", "chromium", "arsenic", "fluoride"
    ]
    for p in params:
        if p in ql:
            return p
    if "dissolved oxygen" in ql:
        return "do"
    return None


def _telemetry_sql_query(user_query: str) -> dict:
    if not os.path.exists(DB_PATH):
        return {"answer": "Telemetry DB missing.", "context": [], "mode": "sql"}

    ql = user_query.lower()
    city = _extract_city(user_query)
    param = _extract_parameter(user_query)

    if param in AQI_STORAGE_ALIASES:
        param = AQI_STORAGE_ALIASES[param]
    table = "air_history" if param in {"pm2_5", "pm10", "nitrogen_dioxide", "sulphur_dioxide", "ozone", "carbon_monoxide", "ammonia", "pb"} else "water_history"
    value_col = "avg_value" if table == "air_history" else "value"
    param_col = "pollutant_id" if table == "air_history" else "parameter"
    ts_col = "last_update" if table == "air_history" else "timestamp"

    agg = "AVG"
    if "min" in ql:
        agg = "MIN"
    elif "max" in ql:
        agg = "MAX"
    elif "count" in ql or "sample" in ql:
        agg = "COUNT"

    sql = f"SELECT {agg}({value_col}) FROM {table} WHERE 1=1"
    params: list = []
    if city:
        sql += " AND city = ?"
        params.append(city)
    if param:
        sql += f" AND {param_col} = ?"
        params.append(param)

    # Optional year filter if provided in question.
    year_match = re.search(r"\b(20[0-3][0-9])\b", user_query)
    if year_match:
        year = year_match.group(1)
        sql += f" AND substr({ts_col},1,4)=?"
        params.append(year)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        row = cur.fetchone()

    val = row[0] if row else None
    if val is None:
        return {"answer": "No telemetry result for the requested filters.", "context": [], "mode": "sql", "sql": sql}

    city_txt = city if city else "all cities"
    param_txt = param if param else "all parameters"
    return {
        "answer": f"SQL telemetry result: {agg} {param_txt} for {city_txt} = {round(val, 3) if isinstance(val, (int, float)) else val}.",
        "context": [],
        "mode": "sql",
        "sql": sql,
    }


def _vector_policy_query(user_query: str) -> dict:
    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    db = Chroma(persist_directory=CHROMA_PATH, embedding_function=embeddings)
    docs = db.similarity_search(user_query, k=8)
    if not docs:
        return {"answer": "No relevant policy evidence found in indexed PDFs.", "context": [], "mode": "vector"}

    context = _parent_grounded_context(docs)
    llm = OllamaLLM(model=LLM_MODEL, temperature=0.1)
    prompt = f"""
You are an environmental analyst for MAICRAS-India.
Answer from context only. Include at least 2 citations in format [source|page].
If unknown, state data is unavailable.

Question:
{user_query}

Context:
{context}
"""
    answer = llm.invoke(prompt)
    return {"answer": answer, "context": docs, "mode": "vector"}


def _route_mode(user_query: str) -> str:
    qtokens = set(re.findall(r"[a-z0-9_]+", user_query.lower()))
    telemetry_score = len(qtokens.intersection(TELEMETRY_KEYWORDS))
    policy_score = len(qtokens.intersection(POLICY_KEYWORDS))
    if telemetry_score >= 2 and telemetry_score >= policy_score:
        return "sql"
    return "vector"


def get_climate_expert_response(user_query: str):
    try:
        mode = _route_mode(user_query)
        if mode == "sql":
            return _telemetry_sql_query(user_query)
        return _vector_policy_query(user_query)
    except Exception as e:
        logger.error(f"Hybrid Query Error: {e}")
        return {"answer": f"Query error: {e}", "context": [], "mode": "error"}


if __name__ == "__main__":
    print(get_climate_expert_response("Average bod in Kanpur in 2023"))
    print(get_climate_expert_response("What NCAP funding guidance applies to STP upgrades?"))
