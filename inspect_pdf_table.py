import pdfplumber
import os

pdf_path = "WQuality_River-Data-2022.pdf"
if os.path.exists(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        # Check first 5 pages
        for i in range(5):
            page = pdf.pages[i]
            table = page.extract_table()
            if table:
                print(f"--- Page {i} Table Rows ---")
                for row in table[:10]:
                    print(row)
else:
    print(f"File {pdf_path} not found.")
