import fitz
from pathlib import Path

doc = fitz.open("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")
page = doc[16] # Page 17 (0-indexed 16)

# The page size is 595 x 842 points
# The line graph is in the middle of page 17, roughly y = 350 to 650
rect = fitz.Rect(30, 340, 565, 660)

out_dir = Path("ibps_pipeline/output/assets/images")
out_dir.mkdir(parents=True, exist_ok=True)

pix = page.get_pixmap(clip=rect, dpi=200)
pix.save(out_dir / "test_line_graph_p17.png")
print(f"Successfully cropped test_line_graph_p17.png ({pix.width}x{pix.height})")
