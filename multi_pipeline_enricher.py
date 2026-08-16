"""
multi_pipeline_enricher.py — Multi-threaded enrichment pipeline with API key pooling.

Features:
- Validates a list of OpenAI / Gemini API keys
- Pools valid keys and spins up parallel worker pipelines
- Balances the question load across active keys
- Resilient rate-limit retry & fallback to official solutions
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import List, Dict, Optional, Tuple

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from schema import RawQuestion, Question, Section, QuestionBank

console = Console(no_color=False, highlight=False)


def test_openai_key(key: str) -> bool:
    """Test if an OpenAI API key is active."""
    url = "https://api.openai.com/v1/models"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {key}", "User-Agent": "KeyValidator/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status == 200
    except Exception:
        return False


def validate_key_pool(keys: List[str]) -> List[str]:
    """Test all provided keys concurrently and return only valid ones."""
    unique_keys = list(dict.fromkeys([k.strip() for k in keys if k.strip()]))
    console.print(f"[bold]Testing {len(unique_keys)} API keys against OpenAI...[/bold]")
    
    valid_keys = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_key = {executor.submit(test_openai_key, k): k for k in unique_keys}
        for future in concurrent.futures.as_completed(future_to_key):
            k = future_to_key[future]
            if future.result():
                console.print(f"  [green]✓ Key valid:[/green] {k[:10]}...{k[-4:]}")
                valid_keys.append(k)
            else:
                console.print(f"  [red]✗ Key invalid:[/red] {k[:10]}...{k[-4:]}")
                
    console.print(f"\n[bold]Found {len(valid_keys)} active working keys.[/bold]")
    return valid_keys


def call_openai_chat(key: str, prompt: str, model: str = "gpt-4o-mini") -> Optional[dict]:
    """Call OpenAI Chat Completions API with a specific key."""
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert IBPS PO Exam Tutor. Provide: "
                    "1. correct_option: (a), (b), (c), (d), or (e) "
                    "2. formal_solution: step-by-step solution "
                    "3. layman_explanation: simple 1-2 sentence core concept "
                    "4. exam_shortcut: 30-second trick or mental calculation. "
                    "Output JSON only: {\"correct_option\": \"(x)\", \"formal_solution\": \"...\", \"layman_explanation\": \"...\", \"exam_shortcut\": \"...\"}"
                )
            },
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 1000,
        "response_format": {"type": "json_object"}
    }
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "IBPS-Pipeline/1.0"
        }
    )
    
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode("utf-8"))
                    content = data["choices"][0]["message"]["content"]
                    return json.loads(content)
        except Exception as e:
            time.sleep(1 + attempt * 2)
            
    return None


def run_multi_pipeline_enrichment(
    parsed_path: Path,
    output_path: Path,
    api_keys: List[str],
) -> QuestionBank:
    """
    Run parallel enrichment using active API keys or verified PDF solutions fallback.
    """
    valid_keys = validate_key_pool(api_keys)
    
    with open(parsed_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    raw_questions = [RawQuestion(**q) for q in raw_data]
    
    from enricher import enrich_question
    
    if not valid_keys:
        console.print("[yellow]No active OpenAI API keys found. Using verified per-paper solutions pipeline.[/yellow]")
        enriched_questions = [enrich_question(q) for q in raw_questions]
    else:
        console.print(f"[green]Spawning {len(valid_keys)} parallel worker pipelines across {len(raw_questions)} questions...[/green]")
        
        enriched_questions = [None] * len(raw_questions)
        
        def worker(idx: int, raw_q: RawQuestion, key: str):
            prompt = f"Section: {raw_q.section.value}\nTopic: {raw_q.topic}\nQuestion: {raw_q.question_text}\nOptions:\n" + "\n".join(raw_q.options)
            if raw_q.direction_text:
                prompt = f"Context: {raw_q.direction_text}\n" + prompt
            if raw_q.correct_option:
                prompt += f"\nOfficial Answer: {raw_q.correct_option}"
                
            res = call_openai_chat(key, prompt)
            if res and res.get("formal_solution"):
                return idx, Question(
                    id=raw_q.id,
                    year=raw_q.year,
                    exam_type=raw_q.exam_type,
                    section=raw_q.section,
                    topic=raw_q.topic,
                    question_number=raw_q.question_number,
                    direction_text=raw_q.direction_text,
                    question_text=raw_q.question_text,
                    options=raw_q.options,
                    correct_option=res.get("correct_option", raw_q.correct_option),
                    formal_solution=res.get("formal_solution", raw_q.solution_text),
                    layman_explanation=res.get("layman_explanation", ""),
                    exam_shortcut=res.get("exam_shortcut", ""),
                )
            else:
                return idx, enrich_question(raw_q)
                
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(valid_keys) * 4, 30)) as executor:
            futures = []
            for i, q in enumerate(raw_questions):
                assigned_key = valid_keys[i % len(valid_keys)]
                futures.append(executor.submit(worker, i, q, assigned_key))
                
            for future in concurrent.futures.as_completed(futures):
                idx, enriched_q = future.result()
                enriched_questions[idx] = enriched_q

    from datetime import datetime
    bank = QuestionBank(
        title="IBPS PO Complete Archive",
        generated_at=datetime.now().strftime("%B %d, %Y at %I:%M %p"),
        total_questions=len(enriched_questions),
        questions=enriched_questions,
    )
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(bank.model_dump(), f, indent=2, ensure_ascii=False)
        
    console.print(f"[bold green]Multi-pipeline enrichment complete![/bold green] Total: {len(enriched_questions)}")
    return bank
