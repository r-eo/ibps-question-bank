"""
main.py — CLI orchestration for the IBPS PO pipeline.

Provides a unified command-line interface to run the full pipeline
or individual stages (extract, enrich, compile).

Usage:
    python main.py run --input-dir ./raw_inputs/ --output ./output/IBPS_PO_Archive.html
    python main.py extract --input-dir ./raw_inputs/
    python main.py enrich
    python main.py compile --output ./output/IBPS_PO_Archive.html
    python main.py stats
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Add the script's directory to Python path for local imports
sys.path.insert(0, str(Path(__file__).parent))

from schema import QuestionBank

console = Console(highlight=False)
app = typer.Typer(
    name="ibps-pipeline",
    help="🏦 IBPS PO Exam Processing Pipeline — Extract, Enrich, Compile",
    add_completion=False,
)

# Default paths (relative to the script's directory)
SCRIPT_DIR = Path(__file__).parent
DEFAULT_INPUT = SCRIPT_DIR / "raw_inputs"
DEFAULT_INTERMEDIATE = SCRIPT_DIR / "intermediate"
DEFAULT_OUTPUT = SCRIPT_DIR / "output"
DEFAULT_TEMPLATES = SCRIPT_DIR / "templates"


def _print_banner():
    """Print a styled banner."""
    banner = """
[bold blue]╔══════════════════════════════════════════════════╗
║     🏦  IBPS PO Exam Processing Pipeline         ║
║     ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━           ║
║     Extract → Enrich → Compile                    ║
╚══════════════════════════════════════════════════╝[/bold blue]
"""
    console.print(banner)


@app.command()
def run(
    input_dir: Path = typer.Option(
        DEFAULT_INPUT,
        "--input-dir", "-i",
        help="Directory containing raw PDF/text files",
    ),
    output: Path = typer.Option(
        DEFAULT_OUTPUT / "IBPS_PO_Archive.html",
        "--output", "-o",
        help="Output file path (HTML or PDF)",
    ),
    limit: int = typer.Option(
        0,
        "--limit", "-l",
        help="Limit number of PDFs to process (0 = all)",
    ),
    skip_llm: bool = typer.Option(
        False,
        "--skip-llm",
        help="Skip LLM enrichment, use PDF solutions only",
    ),
):
    """Run the full pipeline: Extract → Enrich → Compile."""
    _print_banner()
    
    from extractor import run_extraction
    from enricher import run_enrichment
    from compiler import run_compilation
    
    parsed_path = DEFAULT_INTERMEDIATE / "parsed_raw.json"
    enriched_path = DEFAULT_INTERMEDIATE / "enriched_questions.json"
    cache_path = DEFAULT_INTERMEDIATE / "enrichment_cache.db"
    
    # ── Stage 1: Extract ──
    console.print(Panel("[bold]Stage 1/3: Extraction[/bold]", style="blue"))
    run_extraction(input_dir, parsed_path, limit=limit)
    
    # ── Stage 2: Enrich ──
    console.print(Panel("[bold]Stage 2/3: Enrichment[/bold]", style="purple"))
    run_enrichment(parsed_path, enriched_path, cache_path, use_llm=not skip_llm)
    
    # ── Stage 3: Compile ──
    console.print(Panel("[bold]Stage 3/3: Compilation[/bold]", style="yellow"))
    result = run_compilation(enriched_path, output, DEFAULT_TEMPLATES)
    
    # ── Summary ──
    console.print("\n")
    console.print(Panel(
        f"[bold green]✅ Pipeline complete![/bold green]\n\n"
        f"Output: [link=file:///{Path(result).resolve()}]{result}[/link]\n"
        f"Open in your browser to view the study guide.",
        title="Done",
        border_style="green",
    ))


@app.command()
def extract(
    input_dir: Path = typer.Option(
        DEFAULT_INPUT,
        "--input-dir", "-i",
        help="Directory containing raw PDF files",
    ),
    limit: int = typer.Option(
        0,
        "--limit", "-l",
        help="Limit number of PDFs to process (0 = all)",
    ),
):
    """Extract questions from PDF files only."""
    _print_banner()
    
    from extractor import run_extraction
    
    parsed_path = DEFAULT_INTERMEDIATE / "parsed_raw.json"
    run_extraction(input_dir, parsed_path, limit=limit)


@app.command()
def enrich(
    skip_llm: bool = typer.Option(
        False,
        "--skip-llm",
        help="Skip LLM enrichment, use PDF solutions only",
    ),
):
    """Enrich extracted questions with solutions and explanations."""
    _print_banner()
    
    from enricher import run_enrichment
    
    parsed_path = DEFAULT_INTERMEDIATE / "parsed_raw.json"
    enriched_path = DEFAULT_INTERMEDIATE / "enriched_questions.json"
    cache_path = DEFAULT_INTERMEDIATE / "enrichment_cache.db"
    
    run_enrichment(parsed_path, enriched_path, cache_path, use_llm=not skip_llm)


@app.command()
def compile(
    output: Path = typer.Option(
        DEFAULT_OUTPUT / "IBPS_PO_Archive.html",
        "--output", "-o",
        help="Output file path",
    ),
):
    """Compile enriched questions into a study guide."""
    _print_banner()
    
    from compiler import run_compilation
    
    enriched_path = DEFAULT_INTERMEDIATE / "enriched_questions.json"
    run_compilation(enriched_path, output, DEFAULT_TEMPLATES)


@app.command()
def stats():
    """Print dataset statistics from the enriched question bank."""
    _print_banner()
    
    enriched_path = DEFAULT_INTERMEDIATE / "enriched_questions.json"
    
    if not enriched_path.exists():
        # Try parsed data instead
        parsed_path = DEFAULT_INTERMEDIATE / "parsed_raw.json"
        if parsed_path.exists():
            with open(parsed_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            console.print(f"[yellow]Using parsed data (not enriched yet)[/yellow]")
            console.print(f"Total parsed questions: {len(data)}")
            return
        
        console.print("[red]No data found. Run extraction first.[/red]")
        return
    
    with open(enriched_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    bank = QuestionBank(**data)
    s = bank.stats()
    
    # Summary table
    table = Table(title="📊 IBPS PO Dataset Statistics", show_header=True, header_style="bold blue")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")
    
    table.add_row("Total Questions", str(s["total"]))
    table.add_row("With Solutions", str(s["with_solutions"]))
    table.add_row("", "")  # spacer
    
    # By section
    section_icons = {
        "Quantitative Aptitude": "📐",
        "Reasoning Ability": "🧩",
        "English Language": "📝",
        "General / Banking Awareness": "🏦",
        "Unknown": "❓",
    }
    
    for section, count in s["by_section"].items():
        icon = section_icons.get(section, "📋")
        table.add_row(f"{icon} {section}", str(count))
    
    table.add_row("", "")  # spacer
    
    # By year
    for year, count in s["by_year"].items():
        table.add_row(f"📅 {year}", str(count))
    
    console.print(table)


if __name__ == "__main__":
    app()
