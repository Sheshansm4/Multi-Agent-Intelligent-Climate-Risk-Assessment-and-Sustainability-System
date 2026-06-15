import sqlite3
import pandas as pd
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from knowledge_base.pdf_extractor import run_extraction
from utils.helpers import get_logger

logger = get_logger("WQI-Exporter")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.db")
CSV_OUTPUT = os.path.join(os.path.dirname(__file__), "..", "river_quality_historical.csv")

def export_to_csv():
    # 1. Run extraction first
    logger.info("Starting PDF data extraction to SQLite...")
    try:
        run_extraction()
    except Exception as e:
        logger.error(f"Extraction error: {e}")

    # 2. Connect to DB and Export to CSV
    if not os.path.exists(DB_PATH):
        logger.error("Knowledge Base DB not found after extraction.")
        return

    logger.info("Exporting water_history table to CSV...")
    conn = sqlite3.connect(DB_PATH)
    
    try:
        # Check if table exists
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='water_history'")
        if not cursor.fetchone():
            logger.error("water_history table does not exist in the database.")
            return

        # Fetch all water quality data
        df = pd.read_sql_query("SELECT * FROM water_history", conn)
        
        if df.empty:
            logger.warning("water_history table is empty. No data to export.")
        else:
            df.to_csv(CSV_OUTPUT, index=False)
            logger.info(f"Successfully exported {len(df)} records to {CSV_OUTPUT}")
            print(f"\n✅ SUCCESS: {len(df)} records stored in SQLite and exported to '{os.path.basename(CSV_OUTPUT)}'")
            
    except Exception as e:
        logger.error(f"Export error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    export_to_csv()
