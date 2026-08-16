"""
enricher.py — Solution matching & LLM-assisted enrichment engine.

Handles:
- Matching parsed solutions to extracted questions
- Section-specific enrichment prompts
- LLM API integration (pluggable: OpenAI, Gemini, or stub)
- SQLite caching for resume-on-failure
- Batch processing with progress tracking
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import time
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

from schema import RawQuestion, Question, Section, QuestionBank

console = Console(highlight=False)


# ──────────────────────────────────────────────────────────────────
# SQLite cache for enrichment results
# ──────────────────────────────────────────────────────────────────

class EnrichmentCache:
    """SQLite-backed cache for enriched question data. Allows resuming on failure."""
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self._init_db()
    
    def _init_db(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS enrichment_cache (
                content_hash TEXT PRIMARY KEY,
                correct_option TEXT,
                formal_solution TEXT,
                layman_explanation TEXT,
                exam_shortcut TEXT,
                enriched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()
    
    def get(self, content_hash: str) -> Optional[dict]:
        """Retrieve cached enrichment data by content hash."""
        cursor = self.conn.execute(
            "SELECT correct_option, formal_solution, layman_explanation, exam_shortcut "
            "FROM enrichment_cache WHERE content_hash = ?",
            (content_hash,),
        )
        row = cursor.fetchone()
        if row:
            return {
                "correct_option": row[0],
                "formal_solution": row[1],
                "layman_explanation": row[2],
                "exam_shortcut": row[3],
            }
        return None
    
    def put(self, content_hash: str, data: dict):
        """Store enrichment data in the cache."""
        self.conn.execute(
            "INSERT OR REPLACE INTO enrichment_cache "
            "(content_hash, correct_option, formal_solution, layman_explanation, exam_shortcut) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                content_hash,
                data.get("correct_option", ""),
                data.get("formal_solution", ""),
                data.get("layman_explanation", ""),
                data.get("exam_shortcut", ""),
            ),
        )
        self.conn.commit()
    
    def stats(self) -> int:
        """Return the number of cached entries."""
        cursor = self.conn.execute("SELECT COUNT(*) FROM enrichment_cache")
        return cursor.fetchone()[0]
    
    def close(self):
        self.conn.close()


# ──────────────────────────────────────────────────────────────────
# Section-specific enrichment prompts
# ──────────────────────────────────────────────────────────────────

QUANT_PROMPT = """You are an expert IBPS PO exam tutor specializing in Quantitative Aptitude.

For the following question, provide:
1. **Correct Answer**: The correct option letter
2. **Formal Solution**: Step-by-step algebraic/arithmetic solution showing all work
3. **Layman's Explanation**: Explain the concept in simple everyday language, using a real-world analogy if possible
4. **30-Second Shortcut**: A mental math trick, approximation method, or elimination technique to solve this in under 30 seconds during the exam

Question: {question_text}
Options: {options}
{context}

Respond in this exact JSON format:
{{"correct_option": "(x)", "formal_solution": "...", "layman_explanation": "...", "exam_shortcut": "..."}}"""

REASONING_PROMPT = """You are an expert IBPS PO exam tutor specializing in Reasoning Ability.

For the following question, provide:
1. **Correct Answer**: The correct option letter
2. **Formal Solution**: Step-by-step logical deduction. For puzzles/arrangements, describe the grid placement sequence and elimination of false cases. For syllogisms, break down the Venn diagram logic explicitly.
3. **Layman's Explanation**: Explain the reasoning approach in simple language
4. **30-Second Shortcut**: A quick-check method or elimination trick for the exam

Question: {question_text}
Options: {options}
{context}

Respond in this exact JSON format:
{{"correct_option": "(x)", "formal_solution": "...", "layman_explanation": "...", "exam_shortcut": "..."}}"""

ENGLISH_PROMPT = """You are an expert IBPS PO exam tutor specializing in English Language.

For the following question, provide:
1. **Correct Answer**: The correct option letter
2. **Formal Solution**: Explain the governing grammar rule, comprehension logic, or vocabulary reasoning. State *why* the closest distractor option is incorrect.
3. **Layman's Explanation**: Explain in simple language why the answer is correct
4. **30-Second Shortcut**: A quick identification technique for the exam

Question: {question_text}
Options: {options}
{context}

Respond in this exact JSON format:
{{"correct_option": "(x)", "formal_solution": "...", "layman_explanation": "...", "exam_shortcut": "..."}}"""

GA_PROMPT = """You are an expert IBPS PO exam tutor specializing in General & Banking Awareness.

For the following question, provide:
1. **Correct Answer**: The correct option letter
2. **Formal Solution**: Direct answer with a 2-line background/context note
3. **Layman's Explanation**: One-line simple explanation
4. **30-Second Shortcut**: Any mnemonic or association trick

Question: {question_text}
Options: {options}

Respond in this exact JSON format:
{{"correct_option": "(x)", "formal_solution": "...", "layman_explanation": "...", "exam_shortcut": "..."}}"""

SECTION_PROMPTS = {
    Section.QUANTITATIVE_APTITUDE: QUANT_PROMPT,
    Section.REASONING_ABILITY: REASONING_PROMPT,
    Section.ENGLISH_LANGUAGE: ENGLISH_PROMPT,
    Section.GENERAL_AWARENESS: GA_PROMPT,
    Section.UNKNOWN: QUANT_PROMPT,  # default fallback
}


# ──────────────────────────────────────────────────────────────────
# LLM providers (pluggable)
# ──────────────────────────────────────────────────────────────────

class LLMProvider:
    """Base class for LLM providers."""
    
    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class StubLLMProvider(LLMProvider):
    """
    Stub provider that generates placeholder enrichment data.
    Used when no LLM API key is configured.
    """
    
    def generate(self, prompt: str) -> str:
        return json.dumps({
            "correct_option": "",
            "formal_solution": "",
            "layman_explanation": "",
            "exam_shortcut": "",
        })


class OpenAIProvider(LLMProvider):
    """OpenAI GPT-4 provider."""
    
    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.api_key = api_key
        self.model = model
    
    def generate(self, prompt: str) -> str:
        try:
            import openai
            client = openai.OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=1500,
            )
            return response.choices[0].message.content or ""
        except ImportError:
            console.print("[red]openai package not installed. Run: pip install openai[/red]")
            return "{}"
        except Exception as e:
            console.print(f"[red]OpenAI API error: {e}[/red]")
            return "{}"


class GeminiProvider(LLMProvider):
    """Google Gemini provider."""
    
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        self.api_key = api_key
        self.model = model
    
    def generate(self, prompt: str) -> str:
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model)
            response = model.generate_content(prompt)
            return response.text or ""
        except ImportError:
            console.print("[red]google-generativeai package not installed. Run: pip install google-generativeai[/red]")
            return "{}"
        except Exception as e:
            console.print(f"[red]Gemini API error: {e}[/red]")
            return "{}"


def get_llm_provider() -> LLMProvider:
    """Detect and return the appropriate LLM provider based on environment variables."""
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    gemini_key = os.environ.get("GOOGLE_API_KEY", "")
    
    if openai_key:
        console.print("[green]Using OpenAI GPT-4o for enrichment[/green]")
        return OpenAIProvider(openai_key)
    elif gemini_key:
        console.print("[green]Using Google Gemini for enrichment[/green]")
        return GeminiProvider(gemini_key)
    else:
        console.print("[yellow]No LLM API key found. Using solution-only enrichment.[/yellow]")
        console.print("[dim]Set OPENAI_API_KEY or GOOGLE_API_KEY for full enrichment.[/dim]")
        return StubLLMProvider()


# ──────────────────────────────────────────────────────────────────
# Enrichment pipeline
# ──────────────────────────────────────────────────────────────────

def _parse_llm_response(response_text: str) -> dict:
    """Parse JSON from an LLM response, handling markdown code fences."""
    text = response_text.strip()
    
    # Remove markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last lines (```json and ```)
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)
    
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to extract JSON object from the text
        import re
        json_match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
    
    return {}


def enrich_question(
    raw_q: RawQuestion,
    llm: LLMProvider,
    cache: EnrichmentCache,
) -> Question:
    """
    Enrich a single raw question with solutions, explanations, and shortcuts.
    
    Pipeline:
    1. Check cache for existing enrichment
    2. Use existing solution text from PDF if available
    3. Call LLM for missing fields (if provider is not stub)
    4. Cache the result
    """
    content_hash = raw_q.content_hash()
    
    # ── Check cache ──
    cached = cache.get(content_hash)
    if cached and cached.get("formal_solution"):
        return Question(
            id=content_hash,
            year=raw_q.year,
            exam_type=raw_q.exam_type,
            section=raw_q.section,
            question_number=raw_q.question_number,
            direction_text=raw_q.direction_text,
            question_text=raw_q.question_text,
            options=raw_q.options,
            correct_option=cached.get("correct_option", raw_q.correct_option),
            formal_solution=cached.get("formal_solution", ""),
            layman_explanation=cached.get("layman_explanation", ""),
            exam_shortcut=cached.get("exam_shortcut", ""),
        )
    
    # ── Start with existing data from PDF extraction ──
    correct_option = raw_q.correct_option
    formal_solution = raw_q.solution_text
    layman_explanation = ""
    exam_shortcut = ""
    
    # ── Call LLM if available and needed ──
    if not isinstance(llm, StubLLMProvider):
        prompt_template = SECTION_PROMPTS.get(raw_q.section, SECTION_PROMPTS[Section.UNKNOWN])
        
        context = ""
        if raw_q.direction_text:
            context = f"\nContext/Passage: {raw_q.direction_text}"
        
        prompt = prompt_template.format(
            question_text=raw_q.question_text,
            options="\n".join(raw_q.options),
            context=context,
        )
        
        try:
            response = llm.generate(prompt)
            parsed = _parse_llm_response(response)
            
            if parsed:
                if not correct_option and parsed.get("correct_option"):
                    correct_option = parsed["correct_option"]
                if parsed.get("formal_solution"):
                    formal_solution = parsed["formal_solution"]
                layman_explanation = parsed.get("layman_explanation", "")
                exam_shortcut = parsed.get("exam_shortcut", "")
        except Exception as e:
            console.print(f"[red]LLM error for Q{raw_q.question_number}: {e}[/red]")
    
    # ── Cache the result ──
    enrichment_data = {
        "correct_option": correct_option,
        "formal_solution": formal_solution,
        "layman_explanation": layman_explanation,
        "exam_shortcut": exam_shortcut,
    }
    cache.put(content_hash, enrichment_data)
    
    return Question(
        id=content_hash,
        year=raw_q.year,
        exam_type=raw_q.exam_type,
        section=raw_q.section,
        question_number=raw_q.question_number,
        direction_text=raw_q.direction_text,
        question_text=raw_q.question_text,
        options=raw_q.options,
        correct_option=correct_option,
        formal_solution=formal_solution,
        layman_explanation=layman_explanation,
        exam_shortcut=exam_shortcut,
    )


def run_enrichment(
    parsed_path: Path,
    output_path: Path,
    cache_path: Path,
    use_llm: bool = True,
) -> QuestionBank:
    """
    Run the enrichment pipeline on parsed questions.
    
    Args:
        parsed_path: Path to parsed_raw.json
        output_path: Path to write enriched_questions.json
        cache_path: Path for the SQLite cache DB
        use_llm: Whether to attempt LLM enrichment
    """
    # Load parsed questions
    if not parsed_path.exists():
        console.print(f"[red]Parsed data not found at {parsed_path}[/red]")
        console.print("[dim]Run extraction first: python main.py extract[/dim]")
        return QuestionBank()
    
    with open(parsed_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    
    raw_questions = [RawQuestion(**q) for q in raw_data]
    console.print(f"\n[bold]📚 Enriching {len(raw_questions)} questions[/bold]\n")
    
    # Initialize cache and LLM
    cache = EnrichmentCache(cache_path)
    console.print(f"  [dim]Cache: {cache.stats()} entries[/dim]")
    
    if use_llm:
        llm = get_llm_provider()
    else:
        llm = StubLLMProvider()
        console.print("[dim]LLM enrichment disabled — using solution PDFs only[/dim]")
    
    # Process each question
    enriched: list[Question] = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Enriching...", total=len(raw_questions))
        
        for raw_q in raw_questions:
            progress.update(
                task,
                description=f"[cyan]Q{raw_q.question_number} ({raw_q.section.value})[/cyan]",
            )
            
            enriched_q = enrich_question(raw_q, llm, cache)
            enriched.append(enriched_q)
            
            progress.advance(task)
    
    cache.close()
    
    # Build the question bank
    from datetime import datetime
    bank = QuestionBank(
        title="IBPS PO Complete Archive",
        generated_at=datetime.now().isoformat(),
        questions=enriched,
    )
    
    # Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(bank.model_dump(), f, indent=2, ensure_ascii=False)
    
    # Print stats
    stats = bank.stats()
    console.print(f"\n[bold green]✅ Enrichment complete![/bold green]")
    console.print(f"  Total: {stats['total']} questions")
    console.print(f"  With solutions: {stats['with_solutions']}")
    for section, count in stats["by_section"].items():
        console.print(f"  {section}: {count}")
    console.print(f"  [dim]Saved to {output_path}[/dim]")
    
    return bank


if __name__ == "__main__":
    parsed = Path("intermediate/parsed_raw.json")
    output = Path("intermediate/enriched_questions.json")
    cache = Path("intermediate/enrichment_cache.db")
    
    run_enrichment(parsed, output, cache)
