import fitz
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from extractor import PAPER_REGISTRY, clean_pdf_text, extract_pages_text

for spec in PAPER_REGISTRY[:5]:
    q_file = Path(spec["q_file"])
    if spec.get("sol_page_start"):
        text = extract_pages_text(q_file, start_page=1, end_page=spec["sol_page_start"] - 1)
    else:
        text = extract_pages_text(q_file, start_page=1, end_page=None)
        
    print("="*70)
    print(f"File: {spec['q_file']} ({spec['year']})")
    
    # Pattern to find Direction (start - end)
    dir_matches = list(re.finditer(r"(?:^|\n)\s*Directions?\s*\(?\s*(?:Q\.?\s*)?(\d+)\s*[-–to]+\s*(?:Q\.?\s*)?(\d+)\s*\)?\s*[:\.]?\s*", text, re.IGNORECASE))
    
    for i, dm in enumerate(dir_matches):
        start_q = int(dm.group(1))
        end_q = int(dm.group(2))
        
        # Find where Q<start_q> starts
        q_start_match = re.search(rf"(?:^|\n)\s*(?:Q\.?\s*{start_q}\b|{start_q}\.\s)", text[dm.end():])
        if q_start_match:
            raw_dir_content = text[dm.end(): dm.end() + q_start_match.start()].strip()
        elif i + 1 < len(dir_matches):
            raw_dir_content = text[dm.end(): dir_matches[i+1].start()].strip()
        else:
            raw_dir_content = text[dm.end(): dm.end() + 1500].strip()
            
        print(f"\n  [Directions ({start_q}-{end_q})] (Length: {len(raw_dir_content)} chars)")
        print("  " + "\n  ".join(raw_dir_content.split("\n")[:8]))
        if len(raw_dir_content.split("\n")) > 8:
            print("  ...")
