import fitz

doc = fitz.open("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")

for pno in range(12, 26):
    text = doc[pno].get_text()
    if "Directions" in text or "table" in text.lower() or "graph" in text.lower() or "chart" in text.lower():
        print(f"=== PAGE {pno+1} ===")
        print(text[:1200])
        print("="*40)
