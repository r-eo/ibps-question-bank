import fitz
from pathlib import Path

pdf_path = Path("IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf")
doc = fitz.open(pdf_path)

out_dir = Path("ibps_pipeline/output/assets/images")
out_dir.mkdir(parents=True, exist_ok=True)

print(f"Inspecting {pdf_path.name} with {len(doc)} pages...")

img_count = 0
for pno in range(len(doc)):
    page = doc[pno]
    text = page.get_text()
    imgs = page.get_images()
    
    # Check if page has DI or Chart keywords
    has_di = any(kw in text.lower() for kw in ["bar graph", "pie chart", "line graph", "given below", "table shows", "chart shows"])
    
    if imgs and has_di:
        print(f"Page {pno+1} has {len(imgs)} images and DI text:")
        for idx, img_info in enumerate(imgs):
            xref = img_info[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]
            width = base_image["width"]
            height = base_image["height"]
            
            # Filter out tiny icons (logos, watermarks < 100px)
            if width > 120 and height > 100:
                img_count += 1
                img_name = f"page_{pno+1}_img_{img_count}.{image_ext}"
                with open(out_dir / img_name, "wb") as f:
                    f.write(image_bytes)
                print(f"  Extracted chart image: {img_name} ({width}x{height}px)")
