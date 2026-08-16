"""
chart_extractor.py — Detects, crops, and extracts Data Interpretation graphs, 
bar charts, line graphs, pie charts, and data tables directly from the original exam PDFs.
"""

from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import fitz
from rich.console import Console

console = Console(no_color=False, highlight=False)

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
OUTPUT_DIR = SCRIPT_DIR / "output"
ASSETS_DIR = OUTPUT_DIR / "assets" / "images"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
ENRICHED_PATH = SCRIPT_DIR / "intermediate" / "enriched_questions.json"


DI_KEYWORDS = [
    "line graph", "bar graph", "bar chart", "pie chart", "radar graph",
    "table given below", "graph given below", "chart given below",
    "study the following line", "study the following bar", "study the following pie",
    "study the following table", "study the following chart", "study the following graph",
    "shows the total number of", "shows the percentage of", "shows the data related to"
]


def find_and_crop_chart(doc: fitz.Document, start_q: int, end_q: int, dir_text: str, paper_slug: str) -> Optional[Tuple[str, str]]:
    """
    Search pages in PDF for direction block of start_q to end_q and crop the chart area.
    Returns (relative_file_path, base64_data_uri).
    """
    dir_clean = re.sub(r"\s+", " ", dir_text).lower()
    
    for pno in range(len(doc)):
        page = doc[pno]
        page_text = page.get_text()
        page_clean = re.sub(r"\s+", " ", page_text).lower()
        
        # Check if page contains direction for this range (e.g. Directions (80-85) or 80-85)
        has_dir_range = (
            f"({start_q}-{end_q})" in page_clean or 
            f"({start_q} - {end_q})" in page_clean or
            f"({start_q} to {end_q})" in page_clean or
            f"{start_q}-{end_q}" in page_clean
        )
        
        has_kw = any(kw in page_clean for kw in DI_KEYWORDS)
        
        if (has_dir_range and has_kw) or (f"q{start_q}." in page_clean and has_kw):
            # Locate direction text rect
            dir_search = page.search_for(f"({start_q}-{end_q})") or page.search_for(f"{start_q}-{end_q}") or page.search_for("Directions")
            q_search = page.search_for(f"Q{start_q}.") or page.search_for(f"Q.{start_q}") or page.search_for(f"{start_q}.")
            
            page_rect = page.rect
            top_y = 50.0
            bottom_y = page_rect.height - 50.0
            
            if dir_search:
                top_y = dir_search[0].y0 - 10
            if q_search:
                # If question is below the chart
                for qs in q_search:
                    if qs.y0 > top_y + 80:
                        bottom_y = qs.y0 + 5
                        break
            
            # Bound crop area
            clip_rect = fitz.Rect(25, max(40, top_y), page_rect.width - 25, min(page_rect.height - 30, bottom_y))
            
            # Ensure height is at least 150 points for a valid chart
            if clip_rect.height < 120:
                clip_rect = fitz.Rect(25, max(40, top_y), page_rect.width - 25, min(page_rect.height - 30, top_y + 350))
                
            pix = page.get_pixmap(clip=clip_rect, dpi=200)
            
            img_filename = f"{paper_slug}_di_q{start_q}_{end_q}.png"
            img_path = ASSETS_DIR / img_filename
            pix.save(img_path)
            
            # Base64 for zero-dependency standalone HTML
            img_bytes = pix.tobytes("png")
            b64_str = f"data:image/png;base64,{base64.b64encode(img_bytes).decode('utf-8')}"
            
            return (f"assets/images/{img_filename}", b64_str)
            
    return None


def extract_all_di_charts():
    console.print("\n[bold cyan]═══ Extracting All Data Interpretation Charts & Graphs ═══[/bold cyan]")
    
    with open(ENRICHED_PATH, "r", encoding="utf-8") as f:
        bank_data = json.load(f)
        
    questions = bank_data.get("questions", [])
    console.print(f"Loaded {len(questions)} questions.")
    
    # Map questions by paper / source file
    pdf_docs: Dict[str, fitz.Document] = {}
    
    # Find all unique PDF files in project
    for pdf_file in PROJECT_ROOT.glob("*.pdf"):
        try:
            pdf_docs[pdf_file.name] = fitz.open(pdf_file)
        except Exception:
            pass
            
    console.print(f"Loaded {len(pdf_docs)} source PDF documents.")
    
    # Detect DI Question Groups
    chart_count = 0
    di_group_cache: Dict[str, Tuple[str, str]] = {}
    
    for q in questions:
        direction = q.get("direction_text", "")
        sec = q.get("section", "")
        q_num = q.get("question_number", 0)
        year = q.get("year", "")
        
        # Check if question is a DI chart question
        is_di = any(kw in direction.lower() for kw in DI_KEYWORDS)
        
        if is_di and direction:
            # Extract question range from direction (e.g. 80-85)
            range_match = re.search(r"\((\d+)\s*[-–]\s*(\d+)\)", direction)
            if range_match:
                start_q = int(range_match.group(1))
                end_q = int(range_match.group(2))
            else:
                start_q = q_num
                end_q = q_num
                
            cache_key = f"{year}_{start_q}_{end_q}"
            
            if cache_key in di_group_cache:
                q["chart_image_path"], q["chart_image_b64"] = di_group_cache[cache_key]
            else:
                # Search across loaded docs
                found = False
                paper_slug = re.sub(r"[^a-zA-Z0-9]+", "_", year).strip("_")
                
                for doc_name, doc in pdf_docs.items():
                    res = find_and_crop_chart(doc, start_q, end_q, direction, f"{paper_slug}")
                    if res:
                        q["chart_image_path"], q["chart_image_b64"] = res
                        di_group_cache[cache_key] = res
                        chart_count += 1
                        console.print(f"  [green]✓[/green] Extracted DI Chart for [bold]{year}[/bold] Q{start_q}–Q{end_q} ➔ {res[0]}")
                        found = True
                        break
                        
    console.print(f"\n[bold green]Successfully extracted & linked {len(di_group_cache)} unique DI Charts ({chart_count} questions updated)![/bold green]")
    
    # Save enriched questions with chart image links
    with open(ENRICHED_PATH, "w", encoding="utf-8") as f:
        json.dump(bank_data, f, indent=2, ensure_ascii=False)
    console.print(f"Saved updated bank to: {ENRICHED_PATH}")


if __name__ == "__main__":
    extract_all_di_charts()
