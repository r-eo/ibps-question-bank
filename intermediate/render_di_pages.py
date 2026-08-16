import fitz
from pathlib import Path

doc = fitz.open("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")
out_dir = Path("ibps_pipeline/intermediate/rendered_pages")
out_dir.mkdir(parents=True, exist_ok=True)

# Render pages 16, 17, 18 to high-res images
for pno in [15, 16, 17]:
    page = doc[pno]
    pix = page.get_pixmap(dpi=150)
    pix.save(out_dir / f"page_{pno+1}.png")
    print(f"Rendered page_{pno+1}.png ({pix.width}x{pix.height})")
