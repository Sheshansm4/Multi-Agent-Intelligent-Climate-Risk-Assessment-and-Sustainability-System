import pdfplumber
import sqlite3
import os
import re
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config.cities import CITIES
from utils.helpers import get_logger

logger = get_logger("PDF-Extractor")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")

# Parameter mappings (keywords in PDF -> DB parameters)
PARAM_MAP = {
    "ph": "ph",
    "p.h.": "ph",
    "dissolved oxygen": "do",
    "do ": "do",
    "d.o.": "do",
    "bod": "bod",
    "b.o.d.": "bod",
    "bio-chemical oxygen demand": "bod",
    "fecal coliform": "fecal_coliforms",
    "f.c.": "fecal_coliforms",
    "total coliform": "total_coliforms",
    "t.c.": "total_coliforms",
    "total dissolved solids": "tds",
    "tds": "tds",
    "fluoride": "fluoride",
    "arsenic": "arsenic",
    "chromium": "chromium",
    "nitrate": "nitrate"
}

def clean_value(val):
    """Convert PDF string value to float, handling ranges and non-numeric chars."""
    if val is None: return None
    if isinstance(val, (int, float)): return float(val)
    
    # Remove units and special chars
    val = str(val).lower().replace("mg/l", "").replace("mpn/100ml", "").strip()
    
    # Handle "Min Max" in one cell or "Min-Max"
    matches = re.findall(r"(\d+\.?\d*)", val)
    if not matches: return None
    
    # If multiple numbers, return average
    nums = [float(m) for m in matches]
    return sum(nums) / len(nums)

def get_header_indices(table_rows):
    """Identify which column index corresponds to which parameter."""
    indices = {}
    
    # Scan vertically across the first 5 rows to identify column types
    for row_idx in range(min(len(table_rows), 5)):
        row = table_rows[row_idx]
        for col_idx, cell in enumerate(row):
            if not cell: continue
            text = str(cell).replace("\n", " ").strip().lower()
            
            # CORE COLUMNS
            if any(kw in text for kw in ["stn", "code", "station code"]):
                if "stn_code" not in indices: indices["stn_code"] = col_idx
            if any(kw in text for kw in ["location", "monitoring", "river", "well"]):
                if "location" not in indices: indices["location"] = col_idx
            if "state" in text:
                if "state" not in indices: indices["state"] = col_idx
                
            # PARAMETERS
            for kw, db_param in PARAM_MAP.items():
                # Flexible matching: exact or shorthand or part of a longer string
                if kw == text or (len(kw) <= 3 and f" {kw} " in f" {text} ") or (len(kw) > 3 and kw in text):
                    if db_param not in indices:
                        indices[db_param] = col_idx
                        
    return indices

def process_pdf(pdf_path):
    year_match = re.search(r"202\d", pdf_path)
    year = year_match.group(0) if year_match else "2024"
    
    logger.info(f"Processing {os.path.basename(pdf_path)} ({year})...")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    total_inserted = 0
    
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            table = page.extract_table()
            if not table or len(table) < 3: continue
            
            indices = get_header_indices(table)
            if "location" not in indices: continue
            
            for i, row in enumerate(table):
                # 1. Skip if row is empty or too short
                if not row or len(row) < 3: continue
                
                # 2. Skip obvious header text
                row_str = " ".join([str(x) for x in row if x]).lower()
                if any(x in row_str for x in ["monitoring location", "bis specification", "limit", "is 10500"]):
                    continue
                
                # 3. Locate the 'Location' column text
                loc_idx = indices.get("location")
                if loc_idx is None: continue
                loc_name = str(row[loc_idx]) if row[loc_idx] else ""
                if not loc_name or len(loc_name) < 3: continue
                
                # 4. City Mapping Logic (Enhanced)
                target_city = None
                loc_clean = loc_name.lower().replace(",", " ").replace("-", " ")
                
                # Check for direct matches or aliases
                for city, meta in CITIES.items():
                    c_lower = city.lower()
                    if c_lower in loc_clean or (c_lower == "prayagraj" and "allahabad" in loc_clean):
                        target_city = city
                        break
                
                # If still not found, check the State column (if identified)
                if not target_city and "state" in indices and row[indices["state"]]:
                    state_val = str(row[indices["state"]]).lower()
                    for city, meta in CITIES.items():
                        if meta["state"].lower() in state_val and city.lower() in loc_clean:
                            target_city = city
                            break
                
                if not target_city: continue
                # logger.info(f"Target matched: {target_city} for {loc_name}")
                
                stn_code = str(row[indices.get("stn_code", 0)]) if indices.get("stn_code") else "Unknown"
                timestamp = f"{year}-06-01T12:00:00Z" # Mid-year proxy
                
                for db_param, idx in indices.items():
                    if db_param in ["stn_code", "location", "state"]: continue
                    
                    # Some tables have Min and Max in separate columns (idx and idx+1)
                    val_str = str(row[idx])
                    if idx + 1 < len(row) and row[idx+1] and re.search(r"\d", str(row[idx+1])):
                         val_str += " " + str(row[idx+1])
                    
                    val = clean_value(val_str)
                    if val is not None:
                        try:
                            cursor.execute('''
                                INSERT OR IGNORE INTO water_history 
                                (city, river, station, timestamp, parameter, value, unit)
                                VALUES (?, ?, ?, ?, ?, ?, ?)
                            ''', (
                                target_city, 
                                CITIES[target_city]["river"],
                                stn_code,
                                timestamp,
                                db_param,
                                val,
                                "mg/L" if db_param not in ["ph", "fecal_coliforms", "total_coliforms"] else "unit"
                            ))
                            if cursor.rowcount > 0:
                                total_inserted += 1
                        except Exception as e:
                            continue
            
            conn.commit()
            
    conn.close()
    return total_inserted

def run_extraction():
    patterns = [
        "WQuality_River-Data-*.pdf",
        "Water_Quality_data_of_Med_Min_River_*.pdf",
        "NWMP_DATA_*.pdf"
    ]
    
    root_dir = os.path.join(os.path.dirname(__file__), "..")
    import glob
    pdfs = []
    for p in patterns:
        pdfs.extend(glob.glob(os.path.join(root_dir, p)))
    
    pdfs = sorted(list(set(pdfs)))
    
    if not pdfs:
        logger.error("No water quality PDFs found for extraction.")
        return

    logger.info(f"Found {len(pdfs)} PDFs for structured extraction.")
    
    grand_total = 0
    for pdf in pdfs:
        count = process_pdf(pdf)
        logger.info(f" -> Extracted {count} data points from {os.path.basename(pdf)}")
        grand_total += count
        
    print(f"\n✅ SUCCESS: Extracted {grand_total} structured water quality records into KB.")

if __name__ == "__main__":
    run_extraction()
