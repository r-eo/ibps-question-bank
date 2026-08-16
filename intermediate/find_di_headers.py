import fitz
import json

doc = fitz.open("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")

for pno in range(14, 25):
    text = doc[pno].get_text()
    lines = text.split("\n")
    for l in lines:
        if any(kw in l.lower() for kw in ["direction", "table", "bar", "chart", "graph", "given below", "line graph", "pie chart"]):
            print(f"Page {pno+1}: {l[:100]}")
