"""
extractor.py — Ingestion & PDF text extraction engine for IBPS PO papers.

Handles:
- PDF text extraction via pdfplumber
- Question boundary detection with regex patterns
- Section classification heuristics
- Year/exam metadata extraction from filenames
- Passage/caselet context grouping
- Solution PDF parsing and matching
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Optional

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from schema import RawQuestion, Section

console = Console(highlight=False)

# ──────────────────────────────────────────────────────────────────
# Filename → metadata extraction
# ──────────────────────────────────────────────────────────────────

# Patterns to extract year from filenames
YEAR_PATTERNS = [
    r"(\d{4})",  # Any 4-digit number (first match = year)
]

# Patterns to identify exam type
EXAM_TYPE_PATTERNS = [
    (r"(?i)mains", "Mains"),
    (r"(?i)prelims|pre\b", "Prelims"),
]

# Patterns to identify solution PDFs
SOLUTION_INDICATORS = [
    r"(?i)solution",
    r"(?i)\bans\b",
    r"(?i)answer",
]

SHIFT_PATTERNS = [
    r"(?i)(?:shift|slot)\s*[-_]?\s*(\d+)",
    r"(?i)(\d+)\s*(?:st|nd|rd|th)\s*shift",
]

DATE_PATTERNS = [
    r"(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?(?:January|February|March|April|May|June|July|August|September|October|November|December)",
    r"(\d{1,2})-(\w+)-(\d{4})",
]


def extract_file_metadata(filepath: Path) -> dict:
    """Extract year, exam type, shift info from a PDF filename."""
    name = filepath.stem  # filename without extension
    
    # Extract year
    year = ""
    year_matches = re.findall(r"(\d{4})", name)
    for ym in year_matches:
        y = int(ym)
        if 2010 <= y <= 2030:
            year = ym
            break
    
    # Extract exam type
    exam_type = "Prelims"  # default
    for pattern, etype in EXAM_TYPE_PATTERNS:
        if re.search(pattern, name):
            exam_type = etype
            break
    
    # Check if it's a solution file
    is_solution = any(re.search(p, name) for p in SOLUTION_INDICATORS)
    
    # Extract shift info
    shift = ""
    for pattern in SHIFT_PATTERNS:
        m = re.search(pattern, name)
        if m:
            shift = f"Shift {m.group(1)}"
            break
    
    # Extract date info
    date_info = ""
    for pattern in DATE_PATTERNS:
        m = re.search(pattern, name, re.IGNORECASE)
        if m:
            date_info = m.group(0)
            break
    
    # Build year descriptor
    year_desc = year
    if exam_type:
        year_desc = f"{year} {exam_type}"
    if shift:
        year_desc = f"{year_desc} {shift}"
    if date_info:
        year_desc = f"{year_desc} ({date_info})"
    
    # Detect section-specific files
    section_specific = ""
    if re.search(r"(?i)quant", name):
        section_specific = "Quantitative Aptitude"
    elif re.search(r"(?i)reason", name):
        section_specific = "Reasoning Ability"
    elif re.search(r"(?i)english", name):
        section_specific = "English Language"
    elif re.search(r"(?i)general|banking|aware", name):
        section_specific = "General / Banking Awareness"
    
    return {
        "year": year,
        "year_desc": year_desc.strip(),
        "exam_type": exam_type,
        "is_solution": is_solution,
        "shift": shift,
        "date_info": date_info,
        "section_specific": section_specific,
        "filename": filepath.name,
    }


# ──────────────────────────────────────────────────────────────────
# PDF text extraction
# ──────────────────────────────────────────────────────────────────

def extract_text_from_pdf(filepath: Path) -> str:
    """Extract all text from a PDF using pdfplumber."""
    import pdfplumber
    
    full_text = []
    try:
        with pdfplumber.open(str(filepath)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    full_text.append(text)
    except Exception as e:
        console.print(f"[red]Error reading {filepath.name}: {e}[/red]")
        return ""
    
    return "\n\n".join(full_text)


def normalize_text(text: str) -> str:
    """Normalize common encoding artifacts and whitespace."""
    # Fix common unicode issues
    replacements = {
        "\u2019": "'", "\u2018": "'",
        "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-",
        "\u00a0": " ", "\u2022": "*",
        "\ufb01": "fi", "\ufb02": "fl",
        "\u2264": "<=", "\u2265": ">=",
        "\u00d7": "x", "\u00f7": "/",
        "\u221a": "sqrt",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    # Remove common PDF footer/header watermarks
    watermark_patterns = [
        r"\b\d+\s*www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\s*\|\s*Adda247\s*App\b",
        r"\bwww\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\s*\|\s*Adda247\s*App\b",
        r"\b\d+\s*Adda247\s+Publications\s+For\s+More\s+Study\s+Material\s+Visit:\s*adda247\.com\b",
        r"\bAdda247\s+Publications\s+For\s+More\s+Study\s+Material\s+Visit:\s*adda247\.com\b",
        r"\bwww\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b",
        r"\bAdda247\s*App\b",
        r"\bBankersadda\b",
        r"\bCareerpower\b",
    ]
    for p in watermark_patterns:
        text = re.sub(p, "", text, flags=re.IGNORECASE)

    # Collapse excessive whitespace but preserve paragraph breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    
    return text.strip()


def clean_watermarks(text: str) -> str:
    """Strip website watermarks and page artifacts from text."""
    watermark_patterns = [
        r"\b\d+\s*www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\s*\|\s*Adda247\s*App\b",
        r"\bwww\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\s*\|\s*Adda247\s*App\b",
        r"\b\d+\s*Adda247\s+Publications\s+For\s+More\s+Study\s+Material\s+Visit:\s*adda247\.com\b",
        r"\bAdda247\s+Publications\s+For\s+More\s+Study\s+Material\s+Visit:\s*adda247\.com\b",
        r"\bwww\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b",
        r"\bAdda247\s*App\b",
        r"\bBankersadda\b",
        r"\bCareerpower\b",
    ]
    for p in watermark_patterns:
        text = re.sub(p, "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


# ──────────────────────────────────────────────────────────────────
# Question parsing
# ──────────────────────────────────────────────────────────────────

# Regex for question start markers: Q1., Q.1, Q 1., Q.1), etc.
QUESTION_START = re.compile(
    r"(?:^|\n)\s*(?:Q\.?\s*(\d+)|(\d+)\s*[\.\)]\s)\.?\s*",
    re.MULTILINE,
)

# Regex for option markers
OPTION_PATTERN = re.compile(
    r"^\s*\(?([a-eA-E])\)?\s*[\.:\s]\s*(.+?)$",
    re.MULTILINE,
)

# Regex for direction/passage blocks
DIRECTION_PATTERN = re.compile(
    r"(?:^|\n)\s*(?:Directions?)\s*[\(:\s]*\s*(?:Q\.?\s*)?(\d+)\s*[-–to]+\s*(?:Q\.?\s*)?(\d+)\s*\)?\s*[:\.]?\s*(.*?)(?=(?:\n\s*(?:Q\.?\s*\d+|Directions?))|$)",
    re.DOTALL | re.IGNORECASE,
)

# Regex for solution markers: S1. Ans.(a), Sol., Answer:, etc.
SOLUTION_START = re.compile(
    r"(?:^|\n)\s*(?:S(\d+)|Sol\s*(\d+)|Answer\s*(\d+))[\.\s]*(?:Ans\.?\s*\(?([a-eA-E])\)?)?",
    re.MULTILINE | re.IGNORECASE,
)

SOLUTION_ANS_PATTERN = re.compile(
    r"S(\d+)\.\s*Ans\.\s*\(?\s*([a-eA-E])\s*\)?",
    re.IGNORECASE,
)


def parse_questions_from_text(text: str, metadata: dict) -> list[RawQuestion]:
    """
    Parse structured questions from extracted PDF text.
    
    Strategy:
    1. Find all direction/passage blocks and map them to question ranges
    2. Split text at question boundaries (Q1., Q2., etc.)
    3. For each question, extract question text and options
    4. Attach passage context from direction blocks
    """
    questions: list[RawQuestion] = []
    
    # ── Step 1: Find direction/passage blocks ──
    direction_map: dict[int, str] = {}  # q_num → direction text
    
    for m in DIRECTION_PATTERN.finditer(text):
        start_q = int(m.group(1))
        end_q = int(m.group(2))
        direction_text = m.group(3).strip() if m.group(3) else ""
        
        # Also capture text between the direction header and first question
        # This is the actual passage/puzzle content
        dir_end = m.end()
        
        for q_num in range(start_q, end_q + 1):
            direction_map[q_num] = direction_text
    
    # ── Step 2: Find all question positions ──
    q_positions: list[tuple[int, int, int]] = []  # (q_num, start_pos, end_pos)
    
    for m in QUESTION_START.finditer(text):
        q_num_str = m.group(1) or m.group(2)
        if q_num_str:
            q_num = int(q_num_str)
            q_positions.append((q_num, m.start(), m.end()))
    
    if not q_positions:
        return questions
    
    # ── Step 3: Extract each question's text block ──
    for i, (q_num, start, header_end) in enumerate(q_positions):
        # End of this question = start of next question (or end of text)
        if i + 1 < len(q_positions):
            end = q_positions[i + 1][1]
        else:
            end = len(text)
        
        q_block = text[header_end:end].strip()
        
        # ── Step 4: Extract options from the question block ──
        options: list[str] = []
        option_matches = list(OPTION_PATTERN.finditer(q_block))
        
        if option_matches:
            # Question text is everything before the first option
            q_text = q_block[:option_matches[0].start()].strip()
            
            for j, om in enumerate(option_matches):
                opt_label = om.group(1).lower()
                opt_text = om.group(2).strip()
                
                # If option text continues to next line (before next option)
                if j + 1 < len(option_matches):
                    between = q_block[om.end():option_matches[j + 1].start()].strip()
                    if between and not re.match(r"^\s*\(?[a-eA-E]\)", between):
                        opt_text = f"{opt_text} {between}"
                
                options.append(f"({opt_label}) {opt_text}")
        else:
            q_text = q_block
        
        # Clean up question text
        q_text = clean_watermarks(re.sub(r"\s+", " ", q_text).strip())
        
        # Skip obviously invalid entries (too short, or just noise)
        if len(q_text) < 5 and not options:
            continue
        
        # ── Step 5: Determine section ──
        section = _classify_section(q_num, q_text, options, metadata)
        
        # ── Step 6: Build the question object ──
        raw_q = RawQuestion(
            source_file=metadata.get("filename", ""),
            year=metadata.get("year_desc", metadata.get("year", "")),
            exam_type=metadata.get("exam_type", ""),
            question_number=q_num,
            section=section,
            direction_text=clean_watermarks(direction_map.get(q_num, "")),
            question_text=q_text,
            options=[clean_watermarks(opt) for opt in options],
        )
        questions.append(raw_q)
    
    return questions


def _classify_section(q_num: int, q_text: str, options: list[str], metadata: dict) -> Section:
    """
    Classify a question into a section based on content heuristics.
    """
    # If the file is section-specific, use that
    sec_specific = metadata.get("section_specific", "")
    if sec_specific:
        try:
            return Section(sec_specific)
        except ValueError:
            pass
    
    text_lower = q_text.lower()
    opts_text = " ".join(options).lower()
    combined = f"{text_lower} {opts_text}"
    
    # English indicators
    english_keywords = [
        "passage", "comprehension", "grammar", "sentence", "paragraph",
        "synonym", "antonym", "vocabulary", "cloze", "fill in the blank",
        "error", "idiomatic", "rearrange", "bold", "highlighted",
        "interchange", "phrase", "no error", "no improvement",
    ]
    if any(kw in combined for kw in english_keywords):
        return Section.ENGLISH_LANGUAGE
    
    # Reasoning indicators
    reasoning_keywords = [
        "seating", "arrangement", "puzzle", "syllogism", "blood relation",
        "direction", "coding", "decoding", "inequality", "input-output",
        "alphanumeric", "order", "ranking", "sit", "left of", "right of",
        "faces", "north", "south", "east", "west", "floor",
        "venn diagram", "conclusion", "statement",
        "meaningful word", "row", "circle",
    ]
    if any(kw in combined for kw in reasoning_keywords):
        return Section.REASONING_ABILITY
    
    # Quantitative indicators
    quant_keywords = [
        "calculate", "ratio", "percentage", "profit", "loss", "interest",
        "speed", "time", "distance", "average", "probability", "equation",
        "quadratic", "series", "simplif", "approximate", "data interpretation",
        "table", "chart", "graph", "total", "quantity", "x^2", "x =",
        "number series", "find the value", "what is the sum",
        "mixture", "alligation", "mensuration", "area", "volume",
    ]
    if any(kw in combined for kw in quant_keywords):
        return Section.QUANTITATIVE_APTITUDE
    
    # General awareness indicators
    ga_keywords = [
        "bank", "rbi", "reserve bank", "gdp", "fiscal", "monetary",
        "capital", "currency", "headquarters", "minister", "scheme",
        "economy", "insurance", "sebi", "nabard",
    ]
    if any(kw in combined for kw in ga_keywords):
        return Section.GENERAL_AWARENESS
    
    # Fallback: use question number ranges (typical for combined papers)
    # English: Q1-30, Reasoning: Q31-65, Quant: Q66-100
    if q_num <= 30:
        return Section.ENGLISH_LANGUAGE
    elif q_num <= 65:
        return Section.REASONING_ABILITY
    elif q_num <= 100:
        return Section.QUANTITATIVE_APTITUDE
    
    return Section.UNKNOWN


# ──────────────────────────────────────────────────────────────────
# Solution extraction from solution PDFs
# ──────────────────────────────────────────────────────────────────

def parse_solutions_from_text(text: str) -> dict[int, dict]:
    """
    Parse solution text and return a map of question_number → {answer, solution_text}.
    
    Handles formats like:
    - S1. Ans.(d) Sol. <explanation>
    - S14. Ans.(d) <explanation>
    """
    solutions: dict[int, dict] = {}
    
    # Find all solution markers
    sol_positions = []
    for m in re.finditer(r"S(\d+)\.\s*Ans\.\s*\(?\s*([a-eA-E])\s*\)?", text, re.IGNORECASE):
        q_num = int(m.group(1))
        answer = m.group(2).lower()
        sol_positions.append((q_num, answer, m.start(), m.end()))
    
    # Extract solution text between markers
    for i, (q_num, answer, start, header_end) in enumerate(sol_positions):
        if i + 1 < len(sol_positions):
            end = sol_positions[i + 1][2]
        else:
            end = len(text)
        
        sol_text = text[header_end:end].strip()
        
        # Clean up: remove "Sol." prefix if present
        sol_text = re.sub(r"^\s*Sol\.\s*", "", sol_text)
        sol_text = re.sub(r"\s+", " ", sol_text).strip()
        
        solutions[q_num] = {
            "correct_option": f"({answer})",
            "solution_text": sol_text,
        }
    
    return solutions


# ──────────────────────────────────────────────────────────────────
# Direction/passage extraction (enhanced)
# ──────────────────────────────────────────────────────────────────

def extract_direction_blocks(text: str) -> dict[tuple[int, int], str]:
    """
    Extract passage/direction blocks and map them to question number ranges.
    
    Returns: {(start_q, end_q): direction_text}
    """
    blocks: dict[tuple[int, int], str] = {}
    
    # Pattern: "Directions (X-Y):" or "Directions (Q.X - Q.Y):"
    dir_pattern = re.compile(
        r"Directions?\s*\(?\s*(?:Q\.?\s*)?(\d+)\s*[-–to]+\s*(?:Q\.?\s*)?(\d+)\s*\)?\s*[:\.]?\s*",
        re.IGNORECASE,
    )
    
    matches = list(dir_pattern.finditer(text))
    
    for i, m in enumerate(matches):
        start_q = int(m.group(1))
        end_q = int(m.group(2))
        
        # Direction text goes from end of this match to either:
        # - the next direction block, or
        # - the first question in this range
        dir_end = m.end()
        
        # Find where the first question in this range starts
        first_q_pattern = re.compile(
            rf"(?:^|\n)\s*Q\.?\s*{start_q}\b",
            re.MULTILINE,
        )
        first_q_match = first_q_pattern.search(text, dir_end)
        
        if first_q_match:
            direction_text = text[dir_end:first_q_match.start()].strip()
        elif i + 1 < len(matches):
            direction_text = text[dir_end:matches[i + 1].start()].strip()
        else:
            # Take up to 2000 chars or end of text
            direction_text = text[dir_end:dir_end + 2000].strip()
        
        # Clean up
        direction_text = re.sub(r"\s+", " ", direction_text).strip()
        
        if direction_text:
            blocks[(start_q, end_q)] = direction_text
    
    return blocks


# ──────────────────────────────────────────────────────────────────
# Main extraction pipeline
# ──────────────────────────────────────────────────────────────────

def process_pdf(filepath: Path) -> tuple[list[RawQuestion], dict[int, dict]]:
    """
    Process a single PDF file and return (questions, solutions).
    
    Solution PDFs return empty questions but populated solutions.
    Question PDFs return populated questions but may have empty solutions.
    """
    metadata = extract_file_metadata(filepath)
    raw_text = extract_text_from_pdf(filepath)
    
    if not raw_text:
        console.print(f"[yellow]  ⚠ No text extracted from {filepath.name}[/yellow]")
        return [], {}
    
    text = normalize_text(raw_text)
    
    # Parse solutions if this is a solution file
    solutions = {}
    if metadata["is_solution"]:
        solutions = parse_solutions_from_text(text)
        console.print(f"  [cyan]📋 Extracted {len(solutions)} solutions[/cyan]")
        return [], solutions
    
    # Parse questions
    questions = parse_questions_from_text(text, metadata)
    
    # Also extract any inline solutions (some papers have Q+A together)
    inline_solutions = parse_solutions_from_text(text)
    if inline_solutions:
        solutions.update(inline_solutions)
    
    # Try to extract enhanced direction blocks
    direction_blocks = extract_direction_blocks(text)
    for (start_q, end_q), dir_text in direction_blocks.items():
        for q in questions:
            if start_q <= q.question_number <= end_q and not q.direction_text:
                q.direction_text = dir_text
    
    console.print(f"  [green]✓ Extracted {len(questions)} questions[/green]")
    if inline_solutions:
        console.print(f"  [cyan]📋 Found {len(inline_solutions)} inline solutions[/cyan]")
    
    return questions, solutions


def run_extraction(
    input_dir: Path,
    output_path: Path,
    limit: int = 0,
) -> tuple[list[RawQuestion], dict[str, dict[int, dict]]]:
    """
    Run extraction across all PDFs in the input directory.
    
    Returns:
        (all_questions, solutions_by_file)
    """
    pdf_files = sorted(input_dir.glob("*.pdf"))
    
    if not pdf_files:
        console.print(f"[red]No PDF files found in {input_dir}[/red]")
        return [], {}
    
    if limit > 0:
        pdf_files = pdf_files[:limit]
    
    console.print(f"\n[bold]📂 Found {len(pdf_files)} PDF files to process[/bold]\n")
    
    all_questions: list[RawQuestion] = []
    all_solutions: dict[str, dict[int, dict]] = {}  # filename → {q_num: solution}
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Extracting...", total=len(pdf_files))
        
        for pdf_file in pdf_files:
            progress.update(task, description=f"[cyan]{pdf_file.name}[/cyan]")
            
            questions, solutions = process_pdf(pdf_file)
            
            all_questions.extend(questions)
            if solutions:
                all_solutions[pdf_file.name] = solutions
            
            progress.advance(task)
    
    # ── Match solutions to questions ──
    matched_count = 0
    for q in all_questions:
        # Look for solutions in matching solution files
        for sol_file, sol_map in all_solutions.items():
            # Try to match by question number
            if q.question_number in sol_map:
                sol = sol_map[q.question_number]
                if not q.correct_option:
                    q.correct_option = sol.get("correct_option", "")
                if not q.solution_text:
                    q.solution_text = sol.get("solution_text", "")
                matched_count += 1
                break
    
    console.print(f"\n[bold green]✅ Extraction complete![/bold green]")
    console.print(f"  Total questions: {len(all_questions)}")
    console.print(f"  Solutions matched: {matched_count}")
    
    # ── Deduplicate ──
    seen_hashes: set[str] = set()
    unique_questions: list[RawQuestion] = []
    dupes = 0
    
    for q in all_questions:
        h = q.content_hash()
        if h not in seen_hashes:
            seen_hashes.add(h)
            unique_questions.append(q)
        else:
            dupes += 1
    
    if dupes:
        console.print(f"  [yellow]Removed {dupes} duplicate questions[/yellow]")
    
    # ── Save to intermediate JSON ──
    output_path.parent.mkdir(parents=True, exist_ok=True)
    data = [q.model_dump() for q in unique_questions]
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    console.print(f"  [dim]Saved to {output_path}[/dim]")
    
    return unique_questions, all_solutions


if __name__ == "__main__":
    # Quick test
    input_dir = Path("raw_inputs")
    output_path = Path("intermediate/parsed_raw.json")
    
    if not input_dir.exists():
        console.print("[red]raw_inputs/ directory not found. Place PDFs there first.[/red]")
    else:
        run_extraction(input_dir, output_path)
