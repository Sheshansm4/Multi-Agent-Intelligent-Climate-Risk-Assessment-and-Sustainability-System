import pandas as pd
import sqlite3
import os

DB_PATH = os.path.join("knowledge_base", "knowledge_base.db")
CSV_PATH = os.path.join("knowledge_base", "maicras_synthetic_wq.csv")

# Param mapping from CSV column to DB parameter name
PARAM_MAP = {
    'do_mgl': 'do',
    'bod_mgl': 'bod',
    'ph': 'ph',
    'nitrate_mgl': 'nitrate',
    'fecal_coliforms_mpn': 'fecal_coliforms',
    'total_coliforms_mpn': 'total_coliforms',
    'tds_mgl': 'tds',
    'boron_mgl': 'boron',
    'arsenic_mgl': 'arsenic',
    'chromium_mgl': 'chromium'
}

def ingest_synthetic_data():
    if not os.path.exists(CSV_PATH):
        print(f"Error: {CSV_PATH} not found.")
        return

    print(f"Reading synthetic data from {CSV_PATH}...")
    df = pd.read_csv(CSV_PATH)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    records_inserted = 0
    
    print("Ingesting into SQLite knowledge_base.db...")
    for _, row in df.iterrows():
        city = row['city']
        river = row['river']
        timestamp = row['timestamp']
        station = "MAICRAS-Synthetic-Station"
        
        for csv_col, db_param in PARAM_MAP.items():
            value = row[csv_col]
            unit = "mg/L" if "_mgl" in csv_col else "unit"
            
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO water_history 
                    (city, river, station, timestamp, parameter, value, unit)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (city, river, station, timestamp, db_param, value, unit))
                if cursor.rowcount > 0:
                    records_inserted += 1
            except Exception as e:
                continue
                
    conn.commit()
    conn.close()
    
    print(f"\n✅ SUCCESS: Ingested {records_inserted} synthetic water records into Knowledge Base.")

if __name__ == "__main__":
    ingest_synthetic_data()
