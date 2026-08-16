"""
extractor.py — High-precision PDF text extraction & solution matching for IBPS PO papers.

Features:
- Deterministic paper-level section mapping (no false keyword guessing)
- Isolated per-paper question and solution extraction (no cross-contamination)
- Support for inline solution splits and separate solution files
- Full passage/direction extraction mapped to question ranges
- Clean header/footer stripping and unicode normalization
- Automatic Topic classification per question
"""

from __future__ import annotations

import fitz  # PyMuPDF
import json
import re
import sys
from pathlib import Path
from typing import Optional

# Ensure clean UTF-8 console output on Windows
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from rich.console import Console

from schema import RawQuestion, Section

console = Console(no_color=False, highlight=False)

# Section definitions
SECTION_ENGLISH = Section.ENGLISH_LANGUAGE
SECTION_REASONING = Section.REASONING_ABILITY
SECTION_QUANT = Section.QUANTITATIVE_APTITUDE
SECTION_GA = Section.GENERAL_AWARENESS

# Comprehensive Paper Registry
PAPER_REGISTRY = [
    # ── 2025 ──
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf",
        "sol_file": None,
        "sol_page_start": 21,
        "year": "2025 Prelims (23 Aug Shift 1)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-23-Aug-2025-2nd-shift.pdf",
        "sol_file": None,
        "sol_page_start": 24,
        "year": "2025 Prelims (23 Aug Shift 2)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-24-Aug-2025-1st-shift.pdf",
        "sol_file": None,
        "sol_page_start": 11,
        "year": "2025 Prelims (24 Aug Shift 1)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # ── 2024 ──
    {
        "q_file": "IBPS-PO-Prelims-Memory-Based-2024-1.pdf",
        "sol_file": None,
        "sol_page_start": 22,
        "year": "2024 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # ── 2023 ──
    {
        "q_file": "IBPS-PO-Prelims-Previous-Year-Paper-2023.pdf",
        "sol_file": None,
        "sol_page_start": 15,
        "year": "2023 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # ── 2021 ──
    {
        "q_file": "Formatted-IBPS-PO-Prelims-2021-Memory-Based-Paper-Based-on-4th-December-2021-1.pdf",
        "sol_file": "Formatted-IBPS-PO-Prelims-2021-Memory-Based-Paper-Based-on-4th-December-2021-Solutions-1.pdf",
        "sol_page_start": None,
        "year": "2021 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # ── 2020 Prelims ──
    {
        "q_file": "IBPS-PO-Pre-2020-Memory-Based-Paper.pdf",
        "sol_file": "Formatted_IBPS_PO_PRE_memory_based_Solution-1_2020.pdf",
        "sol_page_start": 31,
        "year": "2020 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # ── 2020 Mains ──
    {
        "q_file": "IBPS-PO-Mains-English-Language-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 19,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 35, SECTION_ENGLISH),
        ],
    },
    {
        "q_file": "IBPS-PO-Mains-Quantitative-Aptitude-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 15,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 35, SECTION_QUANT),
        ],
    },
    {
        "q_file": "IBPS-PO-Mains-Reasoning-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 16,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 45, SECTION_REASONING),
        ],
    },
    # ── 2019 Prelims ──
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-01.pdf",
        "sol_file": None,
        "sol_page_start": 31,
        "year": "2019 Prelims (Mock 01)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-02.pdf",
        "sol_file": None,
        "sol_page_start": 29,
        "year": "2019 Prelims (Mock 02)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-03.pdf",
        "sol_file": None,
        "sol_page_start": 30,
        "year": "2019 Prelims (Mock 03)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # ── 2019 Mains ──
    {
        "q_file": "ibps-po-mains-2019.pdf",
        "sol_file": "ibps-po-mains-2019-solutions.pdf",
        "sol_page_start": None,
        "year": "2019 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 45, SECTION_REASONING),
            (46, 80, SECTION_QUANT),
            (81, 115, SECTION_ENGLISH),
        ],
    },
    # ── 2018 Prelims ──
    {
        "q_file": "IBPS-PO-Prelims-2018-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 28,
        "year": "2018 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_REASONING),
            (66, 100, SECTION_QUANT),
        ],
    },
    # ── 2017 Prelims ──
    {
        "q_file": "IBPS-PO-Pre-Memory-Based-2017-Mock-01.pdf",
        "sol_file": None,
        "sol_page_start": 31,
        "year": "2017 Prelims (Mock 01)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # ── 2016 Prelims ──
    {
        "q_file": "IBPS-PO-Prelims-2016-English.pdf",
        "sol_file": "IBPS-PO-2016-English-Answers-1.pdf",
        "sol_page_start": None,
        "sol_q_offset": 100,  # S101 -> Q1, S102 -> Q2, etc.
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
        ],
    },
    {
        "q_file": "IBPS-PO-PRE-QUANTITATIVE-APPTITUDEMEMORY-BASED.pdf",
        "sol_file": "SOLUTIONS-QUANT.pdf",
        "sol_page_start": None,
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (36, 70, SECTION_QUANT),
        ],
    },
    {
        "q_file": "Reasoning-ENGLISH-1.pdf",
        "sol_file": "SOLUTIONS-REASONING.pdf",
        "sol_page_start": None,
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
        ],
    },
]


def clean_pdf_text(text: str) -> str:
    """Normalize whitespace and fix unicode / encoding artifacts."""
    if not text:
        return ""
    
    # Common header/footer noise patterns
    noise_patterns = [
        r"(?i)www\.bankersadda\.com\s*\|\s*www\.sscadda\.com\s*\|\s*www\.careerpower\.in\s*\|\s*www\.careeradda\.co\.in",
        r"(?i)www\.bankersadda\.com\s*\|\s*www\.sscadda\.com\s*\|\s*store\.adda247\.com",
        r"(?i)www\.bankersadda\.com\s*\|\s*sscadda\.com\s*\|\s*adda247\.com",
        r"(?i)www\.careerpower\.in\s*\|\s*Adda247\s*App",
        r"(?i)Adda247\s*\|\s*No\.\s*1\s*APP\s*for\s*Banking\s*&\s*SSC\s*Preparation",
        r"(?i)Website:\s*bankersadda\.com\s*\|\s*sscadda\.com\s*\|\s*adda247\.com",
        r"(?i)Email:\s*(?:blogger|contact)@adda247\.com",
        r"(?i)Adda247\s*Publications\s*For\s*More\s*Study\s*Material\s*Visit:\s*adda247\.com",
        r"(?i)^\s*Page\s+\d+\s*$",
        r"(?i)^\s*\d+\s+Adda247.*$",
        r"(?i)^\s*\d+\s+www\..*$",
    ]
    for np in noise_patterns:
        text = re.sub(np, "", text, flags=re.MULTILINE)
    
    # Unicode replacements
    replacements = {
        "\u2019": "'", "\u2018": "'",
        "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ", "\u2022": "*",
        "\ufb01": "fi", "\ufb02": "fl",
        "\u2264": "<=", "\u2265": ">=",
        "\u00d7": "x", "\u00f7": "/",
        "\u221a": "sqrt",
        "\ufffd": "'",  # common broken apostrophe replacement
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    # Normalize excessive spaces
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def format_clean_prose(text: str) -> str:
    """
    Convert 2-column PDF line wrapped text into clean, flowing paragraphs
    while preserving actual paragraph breaks, tables, and numbered/bulleted lists.
    """
    if not text:
        return ""
    
    # Split into raw paragraphs by double newlines
    paragraphs = re.split(r"\n\s*\n", text)
    cleaned_paras = []
    
    for p in paragraphs:
        lines = [line.strip() for line in p.split("\n") if line.strip()]
        if not lines:
            continue
            
        # Check if this paragraph is a table, DI row, or bulleted list
        is_table_or_list = any(
            re.match(r"^(\([a-zA-Z0-9ivxLCDM]+\)|\[[a-zA-Z0-9]+\]|\d+[\.\)]|[A-Z]\s*[:\|]|\b(?:Shops?|Cities|Persons?|Months?|Years?|Items?|Days?|Point\s+[A-Z])\b|.*\|.*|.*:\s*\d+.*)", line)
            for line in lines
        )
        
        if is_table_or_list:
            # Preserve line breaks for tables and bullet lists
            cleaned_paras.append("\n".join(lines))
        else:
            # Join wrapped lines into smooth paragraph text
            joined = " ".join(lines)
            joined = re.sub(r"\s+", " ", joined)
            cleaned_paras.append(joined)
            
    return "\n\n".join(cleaned_paras)


def extract_pages_text(pdf_path: Path, start_page: int = 1, end_page: Optional[int] = None) -> str:
    """Extract and clean text from a page range of a PDF."""
    if not pdf_path.exists():
        console.print(f"[red]File not found: {pdf_path}[/red]")
        return ""
    
    doc = fitz.open(pdf_path)
    end = end_page if end_page is not None else len(doc)
    
    extracted = []
    for p_no in range(start_page - 1, min(end, len(doc))):
        t = doc[p_no].get_text()
        cleaned = clean_pdf_text(t)
        if cleaned:
            extracted.append(cleaned)
    
    return "\n\n".join(extracted)


def classify_topic(section: str, q_text: str, dir_text: str, options: list[str]) -> str:
    """Classify question topic accurately based on question text and direction context."""
    combined = f"{dir_text} {q_text} {' '.join(options)}".lower()
    
    if section == "English Language":
        if any(k in combined for k in ["read the following passage", "read the passage", "passage carefully", "according to the passage", "author", "synonym", "antonym", "inferred from the passage"]):
            return "Reading Comprehension"
        elif any(k in combined for k in ["cloze", "best fits in blank", "blank d", "blank (a)", "blank a", "denoted by a letter"]):
            return "Cloze Test"
        elif any(k in combined for k in ["error", "grammatically correct", "grammatically incorrect", "spot the error", "no error", "contains an error", "contextually and grammatically"]):
            return "Error Spotting"
        elif any(k in combined for k in ["rearrangement", "first sentence", "last sentence", "proper sequence", "parajumble", "coherent paragraph"]):
            return "Para Jumbles"
        elif any(k in combined for k in ["interchange", "word swap", "bold words", "words are highlighted", "rearranged to make"]):
            return "Word Interchange"
        elif any(k in combined for k in ["fill in the blank", "filler", "single blank", "double blank"]):
            return "Fill in the Blanks"
        elif any(k in combined for k in ["phrase replacement", "bold phrase", "no correction required", "improvement"]):
            return "Phrase Replacement"
        elif any(k in combined for k in ["idiom", "phrases", "idiomatic"]):
            return "Idioms & Phrases"
        elif any(k in combined for k in ["column 1", "column 2", "match the column"]):
            return "Column Matching"
        return "Grammar & Vocabulary"
        
    elif section == "Quantitative Aptitude":
        if any(k in combined for k in ["table", "graph", "chart", "line graph", "bar graph", "pie chart", "data interpretation", "caselet", "given below shows", "data given"]):
            return "Data Interpretation"
        elif any(k in combined for k in ["wrong number", "missing number", "series", "number series", "what will come in the place of question mark (?) in the following number series", "what will come in place of (?)"]):
            return "Number Series"
        elif any(k in combined for k in ["x2", "y2", "x^2", "y^2", "quadratic", "two equations (i) and (ii)", "solve both equations", "establish relation"]):
            return "Quadratic Equation"
        elif any(k in combined for k in ["approximate value", "approximation", "simplification", "find the approximate", "value of (?) in following"]):
            return "Simplification & Approximation"
        elif any(k in combined for k in ["speed", "distance", "train", "boat", "stream", "km/hr"]):
            return "Time, Speed & Distance"
        elif any(k in combined for k in ["efficiency", "work", "pipe", "cistern", "tank", "days to complete"]):
            return "Time & Work"
        elif any(k in combined for k in ["interest", "simple interest", "compound interest", "p.a.", "sum of money"]):
            return "Simple & Compound Interest"
        elif any(k in combined for k in ["cost price", "selling price", "profit", "loss", "discount", "marked price", "markup"]):
            return "Profit & Loss"
        elif any(k in combined for k in ["ratio", "proportion", "divided between"]):
            return "Ratio & Proportion"
        elif any(k in combined for k in ["mixture", "alligation", "milk and water", "solution"]):
            return "Mixture & Alligation"
        elif any(k in combined for k in ["probability", "dice", "cards", "balls", "permutation", "combination"]):
            return "Probability & P&C"
        elif any(k in combined for k in ["cylinder", "cone", "sphere", "radius", "perimeter", "area", "volume", "rectangle"]):
            return "Mensuration"
        elif any(k in combined for k in ["age of", "years ago", "years hence", "average age", "average of"]):
            return "Ages & Averages"
        elif any(k in combined for k in ["invested", "partnership", "shares"]):
            return "Partnership"
        return "Arithmetic Word Problems"
        
    elif section == "Reasoning Ability":
        if any(k in combined for k in ["circle", "circular table", "facing centre", "facing center", "facing outside", "square table", "facing north and south"]):
            return "Circular / Square Seating"
        elif any(k in combined for k in ["row", "parallel rows", "linear", "sitting in a line", "facing north", "facing south", "certain number of persons"]):
            return "Linear Seating Arrangement"
        elif any(k in combined for k in ["floor", "flat", "storey building", "box", "boxes", "shelves", "days of the week", "months", "departments", "designation", "general manager", "senior manager"]):
            return "Puzzles (Floor / Box / Day)"
        elif any(k in combined for k in ["syllogism", "only a few", "all gate are", "some ", "no ", "conclusion", "is a possibility"]):
            return "Syllogism"
        elif any(k in combined for k in ["statements:", "conclusions:", ">", "<", "<=", ">="]) and ("<" in combined or ">" in combined):
            return "Inequality"
        elif any(k in combined for k in ["code", "coded as", "code language", "symbol"]):
            return "Coding-Decoding"
        elif any(k in combined for k in ["father", "mother", "sister", "brother", "daughter", "son", "wife", "husband", "family members"]):
            return "Blood Relations"
        elif any(k in combined for k in ["direction", "distance", "walks", "turns right", "turns left", "north", "south", "east", "west", "meter towards"]):
            return "Direction Sense"
        elif any(k in combined for k in ["order", "ranking", "tallest", "heaviest", "shortest", "ranked", "from top", "from bottom"]):
            return "Order & Ranking"
        elif any(k in combined for k in ["pairs of letters", "alphabetical order", "meaningful word", "vowels", "consonants", "digits are rearranged"]):
            return "Alphanumeric & Word Series"
        elif any(k in combined for k in ["input", "step i", "step ii", "machine"]):
            return "Input-Output"
        return "Logical Reasoning"
        
    return "General Section"


# ──────────────────────────────────────────────────────────────────
# Solution Extraction Functions
# ──────────────────────────────────────────────────────────────────

def parse_solutions_text(sol_text: str, q_offset: int = 0) -> dict[int, dict]:
    """
    Parse solution text into a dictionary: q_num -> {correct_option, solution_text}.
    """
    solutions: dict[int, dict] = {}
    
    # Format 1: S(\d+)\.\s*(?:Ans\.?)?\s*\(?([a-eA-E])\)?
    s_pattern = re.compile(
        r"(?:^|\n)\s*S(\d+)\s*[\.:\s]\s*(?:Ans\.?\s*)?\(?\s*([a-eA-E])\s*\)?[\.;]?",
        re.MULTILINE | re.IGNORECASE,
    )
    
    matches = list(s_pattern.finditer(sol_text))
    if matches:
        for i, m in enumerate(matches):
            raw_q_num = int(m.group(1))
            q_num = raw_q_num - q_offset
            answer = f"({m.group(2).lower()})"
            
            start_pos = m.end()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(sol_text)
            
            exp_text = sol_text[start_pos:end_pos].strip()
            exp_text = re.sub(r"^\s*Sol\.?\s*", "", exp_text, flags=re.IGNORECASE)
            exp_text = re.sub(r"\s+", " ", exp_text).strip()
            
            solutions[q_num] = {
                "correct_option": answer,
                "solution_text": exp_text,
            }
        return solutions
    
    # Format 2: Numbered solutions e.g. "1. (d);", "2. (a);" or "36. (a);"
    num_pattern = re.compile(
        r"(?:^|\n)\s*(\d+)[\.\)]\s*\(?\s*([a-eA-E])\s*\)?[\.;]?",
        re.MULTILINE,
    )
    matches = list(num_pattern.finditer(sol_text))
    if matches:
        for i, m in enumerate(matches):
            raw_q_num = int(m.group(1))
            q_num = raw_q_num - q_offset
            answer = f"({m.group(2).lower()})"
            
            start_pos = m.end()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(sol_text)
            
            exp_text = sol_text[start_pos:end_pos].strip()
            exp_text = re.sub(r"^\s*Sol\.?\s*", "", exp_text, flags=re.IGNORECASE)
            exp_text = re.sub(r"\s+", " ", exp_text).strip()
            
            solutions[q_num] = {
                "correct_option": answer,
                "solution_text": exp_text,
            }
        return solutions

    return solutions


# ──────────────────────────────────────────────────────────────────
# Question Extraction Functions
# ──────────────────────────────────────────────────────────────────

def parse_questions_text(text: str, spec: dict) -> list[RawQuestion]:
    """
    Parse questions and complete passage/puzzle/table contexts from PDF text.
    """
    questions: list[RawQuestion] = []
    
    # ── Step 1: Extract direction/passage blocks ──
    dir_pattern = re.compile(
        r"(?:^|\n)\s*Directions?\s*\(?\s*(?:Q\.?\s*)?(\d+)\s*[-–to]+\s*(?:Q\.?\s*)?(\d+)\s*\)?\s*[:\.]?\s*",
        re.IGNORECASE,
    )
    
    dir_matches = list(dir_pattern.finditer(text))
    direction_map: dict[int, str] = {}
    
    for i, dm in enumerate(dir_matches):
        start_q = int(dm.group(1))
        end_q = int(dm.group(2))
        
        # Find where Q<start_q> starts
        q_start_match = re.search(
            rf"(?:^|\n)\s*(?:Q\.?\s*{start_q}\b|{start_q}\.\s(?=[A-Za-z\(\'\"]))",
            text[dm.end():],
        )
        if q_start_match:
            raw_dir = text[dm.end(): dm.end() + q_start_match.start()].strip()
        elif i + 1 < len(dir_matches):
            raw_dir = text[dm.end(): dir_matches[i + 1].start()].strip()
        else:
            raw_dir = text[dm.end(): dm.end() + 2500].strip()
        
        # Clean and un-wrap direction prose
        raw_dir = format_clean_prose(raw_dir)
        raw_dir = raw_dir.strip()
        
        if raw_dir and len(raw_dir) > 5:
            for q_num in range(start_q, end_q + 1):
                direction_map[q_num] = raw_dir

    
    # ── Step 2: Find all question boundaries ──

    q_pattern = re.compile(
        r"(?:^|\n)\s*(?:Q\.?\s*(\d+)|(\d+)\s*[\.\)]\s(?=[A-Za-z\(\'\"]))",
        re.MULTILINE,
    )
    
    q_matches = []
    for m in q_pattern.finditer(text):
        q_num_str = m.group(1) or m.group(2)
        if q_num_str:
            q_num = int(q_num_str)
            if 1 <= q_num <= 200:
                q_matches.append((q_num, m.start(), m.end()))
    
    if not q_matches:
        return questions
    
    # Filter duplicate consecutive q_nums
    filtered_q_matches = []
    for item in q_matches:
        if not filtered_q_matches or item[0] != filtered_q_matches[-1][0]:
            filtered_q_matches.append(item)
        else:
            filtered_q_matches[-1] = item
    
    q_matches = filtered_q_matches
    
    # Section lookup helper
    def get_section_for_q(q_n: int) -> Section:
        for s_start, s_end, s_name in spec.get("sections", []):
            if s_start <= q_n <= s_end:
                return s_name
        return Section.UNKNOWN
    
    for i, (q_num, start_pos, header_end) in enumerate(q_matches):
        end_pos = q_matches[i + 1][1] if i + 1 < len(q_matches) else len(text)
        q_block = text[header_end:end_pos].strip()
        
        # Split options vs question text robustly
        # 1. Look for lowercase option pattern: (a) ... (b) ... (c) ... (d) ... (e)
        low_opt_pattern = re.compile(
            r"(?:^|\n|\s)\(([a-e])\)\s*[:\.]?\s*(.+?)(?=(?:\n\s*\([a-e]\)|\s*\([a-e]\)|$))",
            re.DOTALL,
        )
        all_low_matches = list(low_opt_pattern.finditer(q_block))
        
        # Filter out matches where value is just punctuation like '(a), (b), (c)' in instructions
        valid_low_matches = []
        for m in all_low_matches:
            val_text = m.group(2).strip()
            # If value is just commas/dots/semicolons (like (a), (b), (c) in text), skip it
            if val_text and not re.match(r"^[,\.\:\;\s]+$", val_text):
                valid_low_matches.append(m)

        
        options: list[str] = []
        
        if len(valid_low_matches) >= 3:
            first_opt_pos = valid_low_matches[0].start()
            q_text = q_block[:first_opt_pos].strip()
            for m in valid_low_matches:
                letter = m.group(1).lower()
                val = re.sub(r"\s+", " ", m.group(2).strip())
                val = re.sub(r"\s+\d+\s*$", "", val)
                options.append(f"({letter}) {val}")
        else:
            # Fallback: Uppercase options (A)-(E) at the bottom
            up_opt_pattern = re.compile(
                r"(?:^|\n)\s*\(([A-E])\)\s*[:\.]?\s*(.+?)(?=(?:\n\s*\([A-E]\)|$))",
                re.DOTALL,
            )
            up_matches = list(up_opt_pattern.finditer(q_block))
            if len(up_matches) >= 3:
                selected = up_matches[-5:] if len(up_matches) >= 5 else up_matches
                first_opt_pos = selected[0].start()
                q_text = q_block[:first_opt_pos].strip()
                for m in selected:
                    letter = m.group(1).lower()
                    val = re.sub(r"\s+", " ", m.group(2).strip())
                    val = re.sub(r"\s+\d+\s*$", "", val)
                    options.append(f"({letter}) {val}")
            else:
                q_text = q_block

        
        # Clean leading and trailing punctuation from question text
        q_text = re.sub(r"^[\.\:\)\-\s]+", "", q_text).strip()
        q_text = re.sub(r"\s+", " ", q_text).strip()
        
        if len(q_text) < 3 and not options:
            continue
        
        sec = get_section_for_q(q_num)
        dir_text = direction_map.get(q_num, "")
        topic = classify_topic(sec.value, q_text, dir_text, options)
        
        raw_q = RawQuestion(
            source_file=spec.get("q_file", ""),
            year=spec.get("year", ""),
            exam_type=spec.get("exam_type", "Prelims"),
            question_number=q_num,
            section=sec,
            topic=topic,
            direction_text=dir_text,
            question_text=q_text,
            options=options,
        )
        questions.append(raw_q)

    
    return questions


# ──────────────────────────────────────────────────────────────────
# Paper Processing Pipeline
# ──────────────────────────────────────────────────────────────────

def process_paper_spec(spec: dict, base_dir: Path) -> list[RawQuestion]:
    """Process a single paper spec and return enriched RawQuestions with matching solutions."""
    q_file = base_dir / spec["q_file"]
    if not q_file.exists():
        console.print(f"[yellow]⚠ Question file missing: {spec['q_file']}[/yellow]")
        return []
    
    # 1. Extract Question Text
    if spec.get("sol_page_start"):
        q_text = extract_pages_text(q_file, start_page=1, end_page=spec["sol_page_start"] - 1)
        sol_text = extract_pages_text(q_file, start_page=spec["sol_page_start"], end_page=None)
    else:
        q_text = extract_pages_text(q_file, start_page=1, end_page=None)
        sol_text = ""
    
    # 2. If separate solution file exists
    if spec.get("sol_file"):
        sol_file = base_dir / spec["sol_file"]
        if sol_file.exists():
            sol_text = extract_pages_text(sol_file, start_page=1, end_page=None)
    
    # 3. Parse Questions
    questions = parse_questions_text(q_text, spec)
    
    # 4. Parse Solutions
    q_offset = spec.get("sol_q_offset", 0)
    solutions = parse_solutions_text(sol_text, q_offset=q_offset) if sol_text else {}
    
    # 5. Match Solutions to Questions for this paper
    matched_count = 0
    for q in questions:
        if q.question_number in solutions:
            sol = solutions[q.question_number]
            q.correct_option = sol.get("correct_option", "")
            q.solution_text = sol.get("solution_text", "")
            matched_count += 1
    
    console.print(
        f"  [green]✓ {spec['year']:<30}[/green] "
        f"Qs: {len(questions):3d} | Sols matched: {matched_count:3d}/{len(questions):3d}"
    )
    return questions


def run_extraction(
    input_dir: Path,
    output_path: Path,
    limit: int = 0,
) -> tuple[list[RawQuestion], dict]:
    """
    Run extraction across all configured papers in PAPER_REGISTRY.
    """
    specs = PAPER_REGISTRY
    if limit > 0:
        specs = specs[:limit]
    
    console.print(f"\n[bold]Processing {len(specs)} Exam Papers...[/bold]\n")
    
    all_questions: list[RawQuestion] = []
    
    for spec in specs:
        qs = process_paper_spec(spec, input_dir)
        all_questions.extend(qs)
    
    console.print(f"\n[bold green]Extraction complete![/bold green]")
    console.print(f"  Total questions extracted: {len(all_questions)}")
    
    # Save to intermediate JSON
    output_path.parent.mkdir(parents=True, exist_ok=True)
    data = [q.model_dump() for q in all_questions]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    console.print(f"  Saved raw questions to: {output_path}")
    return all_questions, {}


if __name__ == "__main__":
    script_dir = Path(__file__).resolve().parent
    input_dir = script_dir.parent  # root containing PDF files
    output_path = script_dir / "intermediate" / "parsed_raw.json"
    run_extraction(input_dir, output_path)
