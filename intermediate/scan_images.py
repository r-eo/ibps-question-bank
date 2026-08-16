import fitz
from pathlib import Path

pdf_files = list(Path(".").glob("*.pdf"))
print(f"Found {len(pdf_files)} PDF files in root.")

for pdf_path in pdf_files:
    doc = fitz.open(pdf_path)
    total_imgs = 0
    pages_with_imgs = []
    for pno in range(len(doc)):
        imgs = doc[pno].get_images()
        if imgs:
            total_imgs += len(imgs)
            pages_with_imgs.append(pno + 1)
    if total_imgs > 0:
        print(f"  {pdf_path.name}: {total_imgs} images across pages {pages_with_imgs[:10]}")
