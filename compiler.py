"""
compiler.py — PDF/HTML compilation and typesetting engine for IBPS PO.

Supports:
- Grouped Caselet / Passage Containers (one shared passage with nested questions)
- Direct PDF generation via Headless Chrome / Microsoft Edge
- Self-contained standalone HTML output
- Beautiful exam typesetting, section color-coding, verified solution cards, topic badges, and shortcut callouts
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from jinja2 import Environment, FileSystemLoader
from rich.console import Console

from schema import Question, QuestionBank, Section

console = Console(no_color=False, highlight=False)

# Section display configuration (IBPS PO Prelims Core Sections)
SECTION_CONFIG = {
    Section.ENGLISH_LANGUAGE: {
        "name": "English Language",
        "icon": "📝",
        "css_class": "english",
        "order": 1,
    },
    Section.REASONING_ABILITY: {
        "name": "Reasoning Ability",
        "icon": "🧩",
        "css_class": "reasoning",
        "order": 2,
    },
    Section.QUANTITATIVE_APTITUDE: {
        "name": "Quantitative Aptitude",
        "icon": "📐",
        "css_class": "quant",
        "order": 3,
    },
}


def _group_questions_into_caselets(questions: List[Question]) -> List[Dict]:
    """
    Group consecutive questions sharing the same passage/direction into a caselet container.
    """
    items = []
    i = 0
    while i < len(questions):
        q = questions[i]
        dir_text = (q.direction_text or "").strip()
        
        # If there is a meaningful direction text shared by 1 or more questions
        if dir_text and len(dir_text) > 15:
            group_qs = [q]
            j = i + 1
            while j < len(questions) and (questions[j].direction_text or "").strip() == dir_text:
                group_qs.append(questions[j])
                j += 1
            
            q_numbers = [gq.question_number for gq in group_qs]
            min_q = min(q_numbers)
            max_q = max(q_numbers)
            range_label = f"Q{min_q}" if min_q == max_q else f"Q{min_q} – Q{max_q}"
            
            items.append({
                "is_group": True,
                "direction_text": dir_text,
                "range_label": range_label,
                "start_q": min_q,
                "end_q": max_q,
                "count": len(group_qs),
                "topic": q.topic or "Passage / Caselet Set",
                "questions": group_qs,
            })
            i = j
        else:
            items.append({
                "is_group": False,
                "question": q,
            })
            i += 1
            
    return items


def _group_by_year_with_caselets(questions: List[Question]) -> OrderedDict[str, List[Dict]]:
    """Group questions by year, sorted chronologically, and bundle shared passages into caselets."""
    by_year: dict[str, list[Question]] = {}
    for q in questions:
        year = q.year or "Unknown Year"
        by_year.setdefault(year, []).append(q)
    
    def year_sort_key(year_str: str) -> tuple:
        import re
        nums = re.findall(r"\d{4}", year_str)
        return (int(nums[0]) if nums else 9999, year_str)
    
    sorted_years = sorted(by_year.items(), key=lambda x: year_sort_key(x[0]))
    
    result = OrderedDict()
    for year_str, year_qs in sorted_years:
        year_qs.sort(key=lambda q: q.question_number)
        result[year_str] = _group_questions_into_caselets(year_qs)
        
    return result


def _prepare_template_data(bank: QuestionBank) -> dict:
    """Prepare the full template context from a QuestionBank."""
    by_section = bank.by_section()
    stats = bank.stats()
    
    sections_list = []
    total_active_questions = 0
    total_with_solutions = 0

    for section, config in sorted(SECTION_CONFIG.items(), key=lambda x: x[1]["order"]):
        questions = by_section.get(section, [])
        if not questions:
            continue
        
        by_year_grouped = _group_by_year_with_caselets(questions)
        years_str = ", ".join(by_year_grouped.keys())
        
        count = len(questions)
        total_active_questions += count
        total_with_solutions += sum(1 for q in questions if q.formal_solution or q.correct_option)

        sections_list.append({
            "section": section,
            "name": config["name"],
            "icon": config["icon"],
            "css_class": config["css_class"],
            "count": count,
            "questions": questions,
            "by_year_grouped": by_year_grouped,
            "years": years_str,
        })
    
    return {
        "title": bank.title,
        "generated_at": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
        "total_questions": total_active_questions,
        "with_solutions": total_with_solutions,
        "sections": {s["name"]: s["count"] for s in sections_list},
        "years": list(stats.get("by_year", {}).keys()),
        "sections_list": sections_list,
    }


def find_browser_executable() -> Optional[str]:
    """Find installed Chrome or Edge executable for headless PDF generation."""
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    
    for name in ["chrome", "msedge", "chromium"]:
        which_path = shutil.which(name)
        if which_path:
            return which_path
            
    return None


def clean_html_prompt(prompt: str) -> str:
    """Format question prompts cleanly, converting x2->x² and splitting Equation I and II."""
    if not prompt:
        return ""
    prompt = re.sub(r"\b([a-zA-Z])2\b", r"\1²", prompt)
    prompt = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", prompt)
    prompt = re.sub(r"\b([a-zA-Z])3\b", r"\1³", prompt)
    prompt = prompt.replace("<=", "≤").replace(">=", "≥")
    
    if re.search(r"\bI\..*?\bII\.", prompt):
        parts = re.split(r"(?=\bI\.)", prompt, maxsplit=1)
        intro = parts[0].strip()
        eqs = parts[1].strip() if len(parts) > 1 else ""
        m_eq = re.split(r"(?=\bII\.)", eqs)
        eq1 = m_eq[0].strip() if len(m_eq) > 0 else ""
        eq2 = m_eq[1].strip() if len(m_eq) > 1 else ""
        eq1_clean = re.sub(r"^I\.\s*", "", eq1).strip()
        eq2_clean = re.sub(r"^II\.\s*", "", eq2).strip()
        intro_html = f'<div class="prompt-intro" style="margin-bottom: 0.75rem;">{intro}</div>' if intro else ''
        return f"""
        {intro_html}
        <div class="math-equation-card">
            <div class="eq-item"><span class="eq-tag">I</span> <span class="eq-math">{eq1_clean}</span></div>
            <div class="eq-item"><span class="eq-tag">II</span> <span class="eq-math">{eq2_clean}</span></div>
        </div>
        """
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", prompt)


def clean_html_solution(sol: str) -> str:
    """Format solutions with step highlights, line breaks, and clear typography."""
    if not sol:
        return ""
    sol = re.sub(r"\b([a-zA-Z])2\b", r"\1²", sol)
    sol = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", sol)
    sol = sol.replace("<=", "≤").replace(">=", "≥")
    sol = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", sol)
    sol = re.sub(r"(?:^|\s)(I\.\s*|Equation\s*I\s*:?\s*)", r"\n<div class='sol-step-block'><div class='sol-step-title'>• Solving Equation I:</div>", sol, flags=re.IGNORECASE)
    sol = re.sub(r"(?:^|\s)(II\.\s*|Equation\s*II\s*:?\s*)", r"</div>\n<div class='sol-step-block'><div class='sol-step-title'>• Solving Equation II:</div>", sol, flags=re.IGNORECASE)
    if "<div class='sol-step-block'>" in sol and not sol.endswith("</div>"):
        sol += "</div>"
    sol = re.sub(r"(?<=\d|\))\s+(?=(?:x\s*=|y\s*=|So,\s*|Hence,\s*|Therefore,\s*|Relation|Roots?:))", r"<br>• ", sol, flags=re.IGNORECASE)
    sol = re.sub(r"\n{2,}", "<br><br>", sol)
    sol = sol.replace("\n", "<br>")
    return sol


def clean_html_text(text: str) -> str:
    """Convert markdown formatting to clean HTML."""
    if not text:
        return ""
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = text.replace("\n", "<br>")
    return text


def compile_standalone_html(
    bank: QuestionBank,
    output_path: Path,
    template_dir: Path,
) -> Path:
    """
    Compile into a fully self-contained HTML file with CSS inlined.
    """
    console.print(f"\n[bold]Compiling standalone HTML study guide with Grouped Caselets...[/bold]")
    
    css_path = template_dir / "style.css"
    css_content = ""
    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as cf:
            css_content = cf.read()
    
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["clean_prompt"] = clean_html_prompt
    env.filters["clean_solution"] = clean_html_solution
    env.filters["clean_text"] = clean_html_text
    
    template = env.get_template("study_guide.html")

    data = _prepare_template_data(bank)
    html_content = template.render(**data)
    
    if css_content:
        html_content = html_content.replace(
            '<link rel="stylesheet" href="style.css">',
            f"<style>\n{css_content}\n</style>",
        )
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    file_size_mb = output_path.stat().st_size / (1024 * 1024)
    console.print(f"[bold green]HTML generated:[/bold green] {output_path} ({file_size_mb:.1f} MB)")
    return output_path


def compile_pdf(
    html_path: Path,
    pdf_path: Path,
) -> Path:
    """
    Compile HTML to a publication-quality PDF using Headless Chrome or Edge.
    """
    console.print(f"\n[bold]Generating PDF from {html_path.name}...[/bold]")
    browser_exe = find_browser_executable()
    
    if not browser_exe:
        console.print("[yellow]⚠ Chrome / Edge browser not found for automated PDF export.[/yellow]")
        console.print(f"  Please open {html_path} in your browser and press Ctrl+P -> Save as PDF.")
        return pdf_path
    
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    
    cmd = [
        browser_exe,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=10000",
        f"--print-to-pdf={pdf_path.resolve()}",
        f"file:///{html_path.resolve()}",
    ]
    
    try:
        console.print(f"  Rendering PDF via: [dim]{Path(browser_exe).name}[/dim]")
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        
        if pdf_path.exists() and pdf_path.stat().st_size > 1000:
            pdf_size_mb = pdf_path.stat().st_size / (1024 * 1024)
            console.print(f"[bold green]✅ PDF successfully compiled![/bold green]")
            console.print(f"  Output PDF: {pdf_path} ({pdf_size_mb:.1f} MB)")
            return pdf_path
        else:
            console.print(f"[yellow]PDF creation returned code {res.returncode}.[/yellow]")
    except Exception as e:
        console.print(f"[red]Error during PDF compilation: {e}[/red]")
        
    return pdf_path


def run_compilation(
    enriched_path: Path,
    output_path: Path,
    template_dir: Path,
    generate_pdf_too: bool = True,
) -> Path:
    """Run compilation pipeline (HTML + PDF)."""
    if not enriched_path.exists():
        console.print(f"[red]Enriched questions file not found at {enriched_path}[/red]")
        return output_path
    
    with open(enriched_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    bank = QuestionBank(**data)
    console.print(f"[bold]Loaded {bank.total_questions} verified questions for compilation[/bold]")
    
    html_path = output_path.with_suffix(".html")
    compile_standalone_html(bank, html_path, template_dir)
    
    pdf_path = output_path.with_suffix(".pdf")
    if generate_pdf_too or output_path.suffix.lower() == ".pdf":
        compile_pdf(html_path, pdf_path)
    
    return html_path


if __name__ == "__main__":
    script_dir = Path(__file__).resolve().parent
    enriched = script_dir / "intermediate" / "enriched_questions.json"
    output = script_dir / "output" / "IBPS_PO_Archive.html"
    templates = script_dir / "templates"
    run_compilation(enriched, output, templates, generate_pdf_too=True)
