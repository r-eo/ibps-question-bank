"""
Test refined question splitting logic across all 19 papers.
"""
import sys
import re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from extractor import PAPER_REGISTRY, extract_pages_text

def split_question_and_options(q_block: str) -> tuple[str, list[str]]:
    """
    Split a question block into clean prompt and options (a)-(e).
    """
    q_block = q_block.strip()
    
    # 1. Look for lowercase option pattern: (a) ... (b) ... (c) ... (d) ... (e)
    # Match lines or items starting with (a), (b), (c), (d), (e)
    lowercase_opt_pattern = re.compile(
        r"(?:^|\n|\s)\(([a-e])\)\s*[:\.]?\s*(.+?)(?=(?:\n\s*\([a-e]\)|\s*\([a-e]\)|$))",
        re.DOTALL,
    )
    
    low_matches = list(lowercase_opt_pattern.finditer(q_block))
    if len(low_matches) >= 3:
        # Find the start of the option cluster (the first (a) in the contiguous series)
        # To avoid matching (a) if someone writes 'as a result (a) ...', find the (a) that leads to (b), (c)...
        first_opt_pos = low_matches[0].start()
        q_text = q_block[:first_opt_pos].strip()
        
        options = []
        for m in low_matches:
            letter = m.group(1).lower()
            val = re.sub(r"\s+", " ", m.group(2).strip())
            # Clean trailing noise like page numbers
            val = re.sub(r"\s+\d+\s*$", "", val)
            options.append(f"({letter}) {val}")
        return q_text, options
        
    # 2. Fallback: Uppercase options (A)-(E) at the bottom
    uppercase_opt_pattern = re.compile(
        r"(?:^|\n)\s*\(([A-E])\)\s*[:\.]?\s*(.+?)(?=(?:\n\s*\([A-E]\)|$))",
        re.DOTALL,
    )
    up_matches = list(uppercase_opt_pattern.finditer(q_block))
    if len(up_matches) >= 3:
        # Take the last contiguous cluster
        selected = up_matches[-5:] if len(up_matches) >= 5 else up_matches
        first_opt_pos = selected[0].start()
        q_text = q_block[:first_opt_pos].strip()
        options = []
        for m in selected:
            letter = m.group(1).lower()
            val = re.sub(r"\s+", " ", m.group(2).strip())
            val = re.sub(r"\s+\d+\s*$", "", val)
            options.append(f"({letter}) {val}")
        return q_text, options
        
    return q_block, []

print("Refined parser helper created.")
