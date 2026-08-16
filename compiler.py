"""
compiler.py — PDF/HTML compilation and typesetting engine.

Renders the enriched question bank into a beautifully formatted study document
using HTML+CSS templates via Jinja2.

Supports:
- Standalone HTML output (always works, no extra dependencies)
- Print-optimized layout for "Save as PDF" from browser
- Section color-coding, question cards, solution cards, shortcut callouts
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Optional

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from jinja2 import Environment, FileSystemLoader
from rich.console import Console

from schema import Question, QuestionBank, Section

console = Console(highlight=False)


# Section display configuration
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
    Section.GENERAL_AWARENESS: {
        "name": "General / Banking Awareness",
        "icon": "🏦",
        "css_class": "ga",
        "order": 4,
    },
    Section.UNKNOWN: {
        "name": "Miscellaneous",
        "icon": "📋",
        "css_class": "quant",
        "order": 5,
    },
}


def _group_by_year(questions: list[Question]) -> OrderedDict[str, list[Question]]:
    """Group questions by year, sorted chronologically."""
    by_year: dict[str, list[Question]] = {}
    for q in questions:
        year = q.year or "Unknown Year"
        by_year.setdefault(year, []).append(q)
    
    # Sort by year (extract numeric year for sorting)
    def year_sort_key(year_str: str) -> tuple:
        import re
        nums = re.findall(r"\d{4}", year_str)
        return (int(nums[0]) if nums else 9999, year_str)
    
    return OrderedDict(
        sorted(by_year.items(), key=lambda x: year_sort_key(x[0]))
    )


def _prepare_template_data(bank: QuestionBank) -> dict:
    """Prepare the full template context from a QuestionBank."""
    by_section = bank.by_section()
    stats = bank.stats()
    
    # Build sections list with metadata
    sections_list = []
    for section, config in sorted(SECTION_CONFIG.items(), key=lambda x: x[1]["order"]):
        questions = by_section.get(section, [])
        if not questions:
            continue
        
        # Sort questions by year, then question number
        questions.sort(key=lambda q: (q.year, q.question_number))
        
        # Group by year
        by_year = _group_by_year(questions)
        
        # Get years list
        years_str = ", ".join(by_year.keys())
        
        sections_list.append({
            "section": section,
            "name": config["name"],
            "icon": config["icon"],
            "css_class": config["css_class"],
            "count": len(questions),
            "questions": questions,
            "by_year": by_year,
            "years": years_str,
        })
    
    return {
        "title": bank.title,
        "generated_at": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
        "total_questions": bank.total_questions,
        "with_solutions": stats.get("with_solutions", 0),
        "sections": stats.get("by_section", {}),
        "years": list(stats.get("by_year", {}).keys()),
        "sections_list": sections_list,
    }


def compile_html(
    bank: QuestionBank,
    output_path: Path,
    template_dir: Path,
) -> Path:
    """
    Compile the question bank into a standalone HTML study guide.
    
    Args:
        bank: The enriched QuestionBank
        output_path: Path for the output HTML file
        template_dir: Path to the templates/ directory
    
    Returns:
        Path to the generated HTML file
    """
    console.print(f"\n[bold]📖 Compiling study guide...[/bold]")
    
    # Set up Jinja2 environment with autoescape enabled to prevent < and > from forming accidental HTML tags
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    
    template = env.get_template("study_guide.html")
    
    # Prepare template data
    data = _prepare_template_data(bank)
    
    # Render
    html_content = template.render(**data)
    
    # Write output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Also copy the CSS to the output directory
    css_src = template_dir / "style.css"
    css_dst = output_path.parent / "style.css"
    if css_src.exists():
        shutil.copy2(str(css_src), str(css_dst))
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    # Print stats
    console.print(f"\n[bold green]✅ Study guide compiled successfully![/bold green]")
    console.print(f"  Output: [link=file:///{output_path.resolve()}]{output_path}[/link]")
    console.print(f"  Total questions: {data['total_questions']}")
    console.print(f"  Sections: {len(data['sections_list'])}")
    for sec in data["sections_list"]:
        console.print(f"    {sec['icon']} {sec['name']}: {sec['count']} questions")
    
    return output_path


def compile_standalone_html(
    bank: QuestionBank,
    output_path: Path,
    template_dir: Path,
) -> Path:
    """
    Compile into a fully self-contained HTML file with CSS inlined.
    No external dependencies — can be opened in any browser.
    """
    console.print(f"\n[bold]📖 Compiling standalone HTML study guide...[/bold]")
    
    # Read CSS
    css_path = template_dir / "style.css"
    css_content = ""
    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as f:
            css_content = f.read()
    
    # Set up Jinja2
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    
    template = env.get_template("study_guide.html")
    data = _prepare_template_data(bank)
    html_content = template.render(**data)
    
    # Inline the CSS — replace the <link> tag with <style> block
    if css_content:
        html_content = html_content.replace(
            '<link rel="stylesheet" href="style.css">',
            f"<style>\n{css_content}\n</style>",
        )
    
    # Write
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    file_size_mb = output_path.stat().st_size / (1024 * 1024)
    
    console.print(f"\n[bold green]✅ Standalone HTML compiled![/bold green]")
    console.print(f"  Output: [link=file:///{output_path.resolve()}]{output_path}[/link]")
    console.print(f"  File size: {file_size_mb:.1f} MB")
    console.print(f"  [dim]Open in browser and use Ctrl+P to save as PDF[/dim]")
    
    return output_path


def run_compilation(
    enriched_path: Path,
    output_path: Path,
    template_dir: Path,
    standalone: bool = True,
) -> Path:
    """
    Run the compilation pipeline.
    
    Args:
        enriched_path: Path to enriched_questions.json
        output_path: Desired output file path
        template_dir: Path to templates/ directory
        standalone: If True, inline CSS for standalone HTML
    """
    # Load enriched data
    if not enriched_path.exists():
        console.print(f"[red]Enriched data not found at {enriched_path}[/red]")
        console.print("[dim]Run enrichment first: python main.py enrich[/dim]")
        return output_path
    
    with open(enriched_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    bank = QuestionBank(**data)
    console.print(f"[bold]Loaded {bank.total_questions} questions for compilation[/bold]")
    
    # Determine output format from extension
    suffix = output_path.suffix.lower()
    
    if suffix == ".html" or suffix == ".htm":
        if standalone:
            return compile_standalone_html(bank, output_path, template_dir)
        else:
            return compile_html(bank, output_path, template_dir)
    elif suffix == ".pdf":
        # Generate HTML first, then advise user to print to PDF
        html_path = output_path.with_suffix(".html")
        result = compile_standalone_html(bank, html_path, template_dir)
        console.print(f"\n[yellow]📌 PDF Note:[/yellow]")
        console.print(f"  HTML generated at: {html_path}")
        console.print(f"  To create PDF: Open in browser → Ctrl+P → Save as PDF")
        console.print(f"  Tip: Use Chrome for best print layout fidelity")
        return result
    else:
        # Default to standalone HTML
        html_path = output_path.with_suffix(".html")
        return compile_standalone_html(bank, html_path, template_dir)


if __name__ == "__main__":
    enriched = Path("intermediate/enriched_questions.json")
    output = Path("output/IBPS_PO_Archive.html")
    templates = Path("templates")
    
    run_compilation(enriched, output, templates)
