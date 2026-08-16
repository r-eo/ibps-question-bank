import fitz

doc = fitz.open("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")

for pno in range(1, 15):
    text = doc[pno].get_text()
    if "Directions" in text and ("(36-" in text or "(51-" in text or "(56-" in text or "table" in text.lower() or "bar" in text.lower() or "chart" in text.lower()):
        print(f"=== PAGE {pno+1} ===")
        print(text[:1200])
        print("="*40)
