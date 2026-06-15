import pdfplumber
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.getcwd())

from config.cities import CITIES

def probe_missing_cities():
    target_cities = [c.upper() for c in CITIES.keys()]
    files = [f for f in os.listdir('.') if f.endswith('.pdf')]
    
    print(f"Searching for: {', '.join(target_cities)}")
    
    for f in files:
        print(f"\n--- PROBING {f} ---")
        try:
            with pdfplumber.open(f) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = (page.extract_text() or "").upper()
                    for city in target_cities:
                        if city in text:
                            lines = text.split('\n')
                            for line in lines:
                                if city in line:
                                    print(f"PAGE {i} | MATCH: {line}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    probe_missing_cities()
