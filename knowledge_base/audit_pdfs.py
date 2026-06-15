import os
import sys
import pdfplumber

# Add project root to sys.path
sys.path.insert(0, os.getcwd())

from config.cities import CITIES

target_cities = [c.upper() for c in CITIES.keys()]
files = [f for f in os.listdir('.') if f.endswith('.pdf')]

print(f"--- STARTING DEEP AUDIT OF {len(files)} PDFs ---")
print(f"Searching for: {', '.join(target_cities)}")

total_city_mentions = 0
for f in files:
    try:
        with pdfplumber.open(f) as pdf:
            city_page_count = 0
            for i, page in enumerate(pdf.pages):
                text = (page.extract_text() or "").upper()
                if any(city in text for city in target_cities):
                    city_page_count += 1
            if city_page_count > 0:
                print(f" -> Found city mentions on {city_page_count} pages in {f}")
                total_city_mentions += city_page_count
    except Exception as e:
        print(f"Error reading {f}: {e}")

print(f"\n--- AUDIT COMPLETE ---")
print(f"Total city-relevant pages found across all PDFs: {total_city_mentions}")
