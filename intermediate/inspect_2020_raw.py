import fitz
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from extractor import extract_pages_text

text = extract_pages_text(Path("IBPS-PO-Pre-2020-Memory-Based-Paper.pdf"), 1, 10)
print("Extracted length:", len(text))

# Find Q10 in text
m_q10 = re.search(r"Q10\..*?(?=Q11\.|$)", text, re.DOTALL)
if m_q10:
    print("=== Raw Q10 from 2020 ===")
    print(m_q10.group(0))

m_q1 = re.search(r"Q1\..*?(?=Q2\.|$)", text, re.DOTALL)
if m_q1:
    print("\n=== Raw Q1 from 2020 ===")
    print(m_q1.group(0))
