import pdfplumber
import json

def inspect_pdf(pdf_path, pages=[5, 6, 7]):
    print(f"--- Inspecting {pdf_path} ---")
    with pdfplumber.open(pdf_path) as pdf:
        for p_idx in pages:
            if p_idx >= len(pdf.pages): continue
            page = pdf.pages[p_idx]
            table = page.extract_table()
            if table:
                print(f"\nPage {p_idx} Table (First 3 rows):")
                for row in table[:3]:
                    print(row)
            else:
                print(f"\nNo table found on page {p_idx}")

if __name__ == "__main__":
    for year in [2022, 2023, 2024]:
        path = f"WQuality_River-Data-{year}.pdf"
        try:
            inspect_pdf(path)
        except Exception as e:
            print(f"Error inspecting {path}: {e}")
