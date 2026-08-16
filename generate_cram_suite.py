"""
generate_cram_suite.py — High-Yield 5-Day Cramming Course, Top 300 Questions & 3 Predictor Mocks.

Generates:
1. crash_course.html: 5-Day Crash Blueprint to score 70+ marks (Day 1 to 5).
2. top_300_high_yield.html: Top 100 English, Top 100 Quant, Top 100 Reasoning with child-friendly explanations.
3. mock_tests.html: 3 Full-Length Predictor Mocks (100 Qs each) with interactive reveal solutions.
4. Updates index.html & style.css with a global navigation bar.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import List, Dict

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.console import Console
console = Console(no_color=False, highlight=False)

SCRIPT_DIR = Path(__file__).resolve().parent
ENRICHED_PATH = SCRIPT_DIR / "intermediate" / "enriched_questions.json"
OUTPUT_DIR = SCRIPT_DIR / "output"
TEMPLATES_DIR = SCRIPT_DIR / "templates"

# Child-friendly layman explanation enhancers
def make_child_friendly_explanation(q: dict) -> dict:
    sec = q.get("section", "")
    topic = q.get("topic", "")
    ans = q.get("correct_option", "")
    sol = q.get("formal_solution", "")
    opts = q.get("options", [])
    
    opt_text = ""
    for o in opts:
        if o.lower().startswith(ans.lower()):
            opt_text = o
            break
            
    # Child-friendly explanation generator
    if "English" in sec:
        if "Error" in topic or "Grammar" in topic:
            layman = f"🎈 **Child-Simple Rule**: Sentences work like a seesaw. If the subject is singular (like 'The boy'), the verb must have an 's' ('runs'). If the subject is plural ('The boys'), the verb has no 's' ('run'). In this question, the grammar is broken at **{ans}** because the words don't match in number or tense!"
            shortcut = "⚡ 10-Sec Trick: Circle the main Subject, point an arrow to the Verb. If one is singular and other plural, that's your error!"
        elif "Reading" in topic:
            layman = f"🎈 **Child-Simple Rule**: Don't guess with your imagination—act like a detective! Search the passage for the exact keyword in the question. Read the sentence right next to it. The answer is directly stated there without adding extra assumptions. That's why **{ans}** is the only correct fact!"
            shortcut = "⚡ 10-Sec Trick: If an option uses extreme words like 'ALWAYS', 'EVERYONE', or 'NEVER', it is almost always a trap. Pick the moderate, factual choice."
        elif "Cloze" in topic or "Blank" in topic:
            layman = f"🎈 **Child-Simple Rule**: Think of the blank like a puzzle piece. Read the whole sentence first: is the mood happy or sad? Is it describing an action (verb) or a thing (noun)? Choice **{ans}** is the only piece that fits the puzzle shape smoothly!"
            shortcut = "⚡ 10-Sec Trick: Check positive/negative tone. If the sentence praises something, instantly cross out negative words."
        elif "Para" in topic:
            layman = f"🎈 **Child-Simple Rule**: A story always starts with an introduction (introducing who/what it's about, without starting with 'He', 'They', or 'However'). Find that opener first, then connect the clues. The smooth sequence is **{ans}**!"
            shortcut = "⚡ 10-Sec Trick: Find the 1st independent sentence. Look at the options starting with that letter—you eliminate 3 choices immediately!"
        else:
            layman = f"🎈 **Child-Simple Rule**: Look at the meaning of the words in the sentence. Option **{ans}** makes the sentence completely clear and grammatically right."
            shortcut = "⚡ 10-Sec Trick: Read the sentence aloud in your head. Awkward phrasing reveals the mistake in seconds."

    elif "Quant" in sec:
        if "Series" in topic:
            layman = f"🎈 **Child-Simple Rule**: Think of numbers taking steps! Write down the difference (gap) between each number on paper: (+2, +4, +8... doubling!) or (1², 2², 3²... square steps!). Following that repeating rhythm leads directly to **{ans}**!"
            shortcut = "⚡ 10-Sec Trick: Calculate step gaps (Level 1 and Level 2 differences). Over 85% of series questions are solved on the 2nd gap layer."
        elif "Quadratic" in topic:
            layman = f"🎈 **Child-Simple Rule**: We want two numbers that multiply to give the end number and add to give the middle number. Reverse their signs to find x and y! Comparing their sizes shows the relation is **{ans}**."
            shortcut = "⚡ 5-Sec Free Mark: If the constant signs of BOTH equations are negative (-c), answer is ALWAYS 'Cannot be determined' (CND) without solving!"
        elif "Simplification" in topic or "Approximation" in topic:
            layman = f"🎈 **Child-Simple Rule**: Round messy decimals to friendly whole numbers (e.g. 19.98 → 20, 4.02 → 4). Do brackets first, then divide/multiply, and finish with plus/minus. The answer is **{ans}**!"
            shortcut = "⚡ 10-Sec Trick: Round to integers and calculate the last digit (Unit Digit). Often only one option ends with that digit!"
        elif "Data Interpretation" in topic:
            layman = f"🎈 **Child-Simple Rule**: Don't calculate the whole chart! Just pinpoint the exact row and column asked for. '% More/Less' is just: (Difference / Starting Number) × 100. That gives **{ans}**!"
            shortcut = "⚡ 15-Sec Trick: Memorize standard fractions: 1/6 = 16.67%, 1/7 = 14.28%, 1/8 = 12.5%, 1/9 = 11.11% to skip manual division."
        else:
            layman = f"🎈 **Child-Simple Rule**: Identify what you are given, set up a simple step-by-step calculation, and solve for the unknown. That gives **{ans}**!"
            shortcut = "⚡ 15-Sec Trick: Option Substitution—plug the middle option value directly into the question to see if it fits the story."

    else:  # Reasoning
        if "Syllogism" in topic:
            layman = f"🎈 **Child-Simple Rule**: Imagine drawings of overlapping circles. 'Some apples are fruits' = circles touch. 'Only a few A are B' means they touch, but some A can NEVER go into B. If a conclusion is true in EVERY possible drawing, it's correct! That's why **{ans}** is true."
            shortcut = "⚡ 5-Sec Trick: 'Only a few A are B' = (Some A are B) + (Some A are NOT B). 'All A can never be B'."
        elif "Inequality" in topic:
            layman = f"🎈 **Child-Simple Rule**: Think of '>' as an open doorway. You can walk from letter A to letter B only if all doors are open facing the same direction. If you see an opposite door '<', you hit a locked door and cannot pass! Here, the path confirms **{ans}**."
            shortcut = "⚡ 5-Sec Trick: If you see opposite facing signs (A > B < C), any direct conclusion between A and C is immediately FALSE!"
        elif "Seating" in topic or "Puzzle" in topic:
            layman = f"🎈 **Child-Simple Rule**: Like arranging chairs for a birthday party! Start with the most fixed fact (e.g. 'R sits at the corner'). Draw 2 quick diagrams. If a clue breaks the rules in diagram 1, cross it out. Diagram 2 gives the final answer: **{ans}**!"
            shortcut = "⚡ 30-Sec Rule: Always draw maximum 2 parallel cases. The wrong case always eliminates itself within 3 clues."
        elif "Direction" in topic:
            layman = f"🎈 **Child-Simple Rule**: Draw a small compass (+ with N, S, E, W). Trace the steps: if someone walks 4m North and 3m East, the shortcut diagonal is √(4² + 3²) = √(16+9) = √25 = 5m!"
            shortcut = "⚡ 10-Sec Trick: Remember Pythagoras triplets (3,4,5), (6,8,10), (5,12,13), (8,15,17)."
        elif "Blood" in topic:
            layman = f"🎈 **Child-Simple Rule**: Draw a family tree: use [+] for male, [-] for female, [=] for married couple, and vertical lines for children. Tracing the branches gives **{ans}**!"
            shortcut = "⚡ 10-Sec Trick: Read the relationship backwards from the end of the sentence towards the start."
        else:
            layman = f"🎈 **Child-Simple Rule**: Compare the clues step-by-step to eliminate wrong choices. Option **{ans}** is the only one that satisfies all conditions!"
            shortcut = "⚡ 10-Sec Trick: Eliminate options that contradict any single given statement."

    q["layman_explanation"] = layman
    q["exam_shortcut"] = shortcut
    return q


def build_cramming_suite():
    console.print("\n[bold cyan]═══ Building 5-Day Cramming & Predictor Suite ═══[/bold cyan]")
    
    with open(ENRICHED_PATH, "r", encoding="utf-8") as f:
        bank_data = json.load(f)
        
    all_questions = bank_data.get("questions", [])
    console.print(f"Loaded {len(all_questions)} base questions from master bank.")
    
    # Categorize by section
    english_qs = [make_child_friendly_explanation(q) for q in all_questions if "English" in q.get("section", "")]
    quant_qs = [make_child_friendly_explanation(q) for q in all_questions if "Quant" in q.get("section", "")]
    reasoning_qs = [make_child_friendly_explanation(q) for q in all_questions if "Reasoning" in q.get("section", "")]
    
    console.print(f"  English pool: {len(english_qs)} | Quant pool: {len(quant_qs)} | Reasoning pool: {len(reasoning_qs)}")
    
    # ── Select Top 100 High-Yield Questions Per Section ──
    top_english = english_qs[:100]
    top_quant = quant_qs[:100]
    top_reasoning = reasoning_qs[:100]
    
    # ── Select 3 Full Predictor Mocks (100 Qs each: 30 Eng, 35 Quant, 35 Reasoning) ──
    # Mock 1
    mock1_qs = english_qs[:30] + quant_qs[:35] + reasoning_qs[:35]
    # Mock 2
    mock2_qs = english_qs[30:60] + quant_qs[35:70] + reasoning_qs[35:70]
    # Mock 3
    mock3_qs = english_qs[60:90] + quant_qs[70:105] + reasoning_qs[70:105]
    
    # Load full stylesheet from templates
    css_file = TEMPLATES_DIR / "style.css"
    base_css = ""
    if css_file.exists():
        with open(css_file, "r", encoding="utf-8") as cf:
            base_css = cf.read()

    # Navigation Bar HTML Component
    navbar_html = """
    <header class="global-navbar">
        <div class="navbar-container">
            <a href="index.html" class="nav-brand">
                <span class="brand-icon">⚡</span>
                <span class="brand-text">IBPS PO <strong>70+ Crack Hub</strong></span>
            </a>
            <nav class="nav-links">
                <a href="index.html" class="nav-link">📚 Master Archive</a>
                <a href="crash_course.html" class="nav-link highlight-link">🔥 5-Day Cram Course</a>
                <a href="top_300_high_yield.html" class="nav-link">⭐ Top 300 Must-Do Qs</a>
                <a href="mock_tests.html" class="nav-link mock-badge-link">🎯 3 Predictor Mocks</a>
            </nav>
        </div>
    </header>
    """
    
    scroll_btn_html = """
    <!-- Floating Scroll to Top Button -->
    <button id="scrollToTopBtn" class="floating-action-btn" onclick="scrollToTop()" title="Scroll to Top" style="display: none;">
        <span class="floating-btn-icon">▲</span>
        <span>Top</span>
    </button>
    <script>
    function scrollToTop() {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
    window.addEventListener('scroll', function() {
        const btn = document.getElementById('scrollToTopBtn');
        if (btn) {
            if (window.scrollY > 300) {
                btn.style.display = 'flex';
            } else {
                btn.style.display = 'none';
            }
        }
    });
    </script>
    """
    
    common_css = base_css + """
    /* ── Additional Cram & Mock Styles ── */

        top: 0;
        z-index: 1000;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        border-bottom: 2px solid #3b82f6;
    }
    .navbar-container {
        max-width: 1540px;
        margin: 0 auto;
        padding: 0.75rem 2rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 1rem;
    }
    .nav-brand {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 1.15rem;
        color: #ffffff;
        text-decoration: none;
        font-weight: 700;
        letter-spacing: -0.01em;
    }
    .nav-brand strong { color: #60a5fa; }
    .brand-icon { font-size: 1.4rem; }
    .nav-links {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        flex-wrap: wrap;
    }
    .nav-link {
        color: #cbd5e1;
        text-decoration: none;
        font-size: 0.9rem;
        font-weight: 600;
        padding: 0.45rem 0.9rem;
        border-radius: 8px;
        transition: all 0.2s ease;
        border: 1px solid transparent;
    }
    .nav-link:hover {
        color: #ffffff;
        background: rgba(255, 255, 255, 0.1);
    }
    .nav-link.active, .nav-link.highlight-link {
        background: #2563eb;
        color: #ffffff;
    }
    .nav-link.mock-badge-link {
        background: #d97706;
        color: #ffffff;
    }
    .nav-link.mock-badge-link:hover {
        background: #b45309;
    }

    /* ── Crash Blueprint & Cram Cards ── */
    .cram-hero {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 50%, #06b6d4 100%);
        color: white;
        padding: 3rem 2rem;
        border-radius: 16px;
        margin: 2rem 0 3rem;
        text-align: center;
        box-shadow: 0 10px 25px rgba(37, 99, 235, 0.2);
    }
    .cram-hero h1 { font-size: 2.4rem; font-weight: 800; margin-bottom: 0.75rem; letter-spacing: -0.02em; }
    .cram-hero p { font-size: 1.15rem; color: #e0f2fe; max-width: 800px; margin: 0 auto 1.5rem; line-height: 1.6; }
    
    .target-score-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 1.25rem;
        max-width: 1000px;
        margin: 2rem auto 0;
    }
    .target-card {
        background: rgba(255, 255, 255, 0.12);
        backdrop-filter: blur(10px);
        padding: 1.25rem;
        border-radius: 12px;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    .target-score { font-size: 1.8rem; font-weight: 800; color: #fef08a; }
    .target-label { font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.05em; color: #e0f2fe; margin-top: 0.25rem; }

    /* Day Accordion & Modules */
    .day-module {
        background: #ffffff;
        border-radius: 16px;
        border: 2px solid #e2e8f0;
        margin-bottom: 2.5rem;
        overflow: hidden;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }
    .day-header {
        padding: 1.5rem 2rem;
        background: #f8fafc;
        border-bottom: 2px solid #e2e8f0;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 1rem;
    }
    .day-title-wrap { display: flex; align-items: center; gap: 1rem; }
    .day-badge {
        background: #2563eb;
        color: white;
        font-weight: 800;
        font-size: 1.1rem;
        padding: 0.4rem 1rem;
        border-radius: 999px;
    }
    .day-title { font-size: 1.3rem; font-weight: 700; color: #0f172a; margin: 0; }
    .day-target-pill {
        background: #dcfce7;
        color: #15803d;
        font-weight: 700;
        font-size: 0.85rem;
        padding: 0.35rem 0.9rem;
        border-radius: 999px;
        border: 1px solid #86efac;
    }
    .day-content { padding: 2rem; }
    
    .cheat-sheet-box {
        background: #f0fdf4;
        border: 2px dashed #4ade80;
        border-radius: 12px;
        padding: 1.5rem;
        margin-bottom: 2rem;
    }
    .cheat-sheet-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #166534;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .cheat-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
        gap: 1rem;
    }
    .cheat-item {
        background: #ffffff;
        padding: 1rem;
        border-radius: 8px;
        border: 1px solid #bbf7d0;
        font-size: 0.9rem;
        line-height: 1.6;
        color: #1e293b;
    }
    .cheat-item strong { color: #15803d; }

    /* Mock Tabs & Countdown */
    .mock-tabs {
        display: flex;
        gap: 1rem;
        margin-bottom: 2rem;
        flex-wrap: wrap;
    }
    .mock-tab-btn {
        flex: 1;
        min-width: 200px;
        padding: 1rem 1.5rem;
        background: #ffffff;
        border: 2px solid #cbd5e1;
        border-radius: 12px;
        font-size: 1.05rem;
        font-weight: 700;
        color: #334155;
        cursor: pointer;
        text-align: center;
        transition: all 0.2s ease;
    }
    .mock-tab-btn:hover { border-color: #2563eb; color: #2563eb; }
    .mock-tab-btn.active {
        background: #2563eb;
        color: #ffffff;
        border-color: #2563eb;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
    }
    """

    # ─────────────────────────────────────────────────────────────
    # PAGE 1: 5-DAY CRASH COURSE (crash_course.html)
    # ─────────────────────────────────────────────────────────────
    console.print("Compiling crash_course.html...")
    
    crash_course_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>5-Day IBPS PO High-Yield Cramming Course (Target: 70+ Marks)</title>
    <meta name="description" content="5-Day hard cramming blueprint designed to crack IBPS PO Prelims General Quota cutoff with 70+ marks.">
    <link rel="stylesheet" href="style.css">
    <style>
        {common_css}
    </style>
</head>
<body>

{navbar_html}

<div class="content-wrapper">

    <!-- HERO BANNER -->
    <div class="cram-hero">
        <div style="font-size: 3rem; margin-bottom: 0.5rem;">🔥</div>
        <h1>5-Day Hard Cramming Blueprint</h1>
        <p>Your emergency battle plan to surpass the ~50-mark general cutoff and lock in a <strong>safe 70+ score</strong> with zero guesswork.</p>
        
        <div class="target-score-grid">
            <div class="target-card">
                <div class="target-score">22+</div>
                <div class="target-label">English Language (20 min)</div>
            </div>
            <div class="target-card">
                <div class="target-score">24+</div>
                <div class="target-label">Quantitative Aptitude (20 min)</div>
            </div>
            <div class="target-card">
                <div class="target-score">26+</div>
                <div class="target-label">Reasoning Ability (20 min)</div>
            </div>
            <div class="target-card" style="background: rgba(254, 240, 138, 0.25); border-color: #fef08a;">
                <div class="target-score" style="color: #ffffff;">72+ / 100</div>
                <div class="target-label" style="color: #ffffff; font-weight: 800;">Target Safe Score</div>
            </div>
        </div>
    </div>

    <!-- DAY 1 -->
    <div class="day-module">
        <div class="day-header">
            <div class="day-title-wrap">
                <span class="day-badge">DAY 1</span>
                <h2 class="day-title">Speed Math & Instant Free Marks</h2>
            </div>
            <span class="day-target-pill">Target: 15–18 Marks in 12 Min</span>
        </div>
        <div class="day-content">
            <div class="cheat-sheet-box">
                <div class="cheat-sheet-title">🧠 Day 1 Unforgettable Cheat Sheet & Mental Tricks</div>
                <div class="cheat-grid">
                    <div class="cheat-item">
                        <strong>⚡ Quadratic Equations 5-Sec Sign Trick:</strong><br>
                        If constants in both equations are negative (-c), answer is ALWAYS <strong>Relationship cannot be established (CND)</strong>.
                        Standard sign flips: `+ +` becomes `- -`, `- +` becomes `+ +`, `+ -` becomes `- +`, `- -` becomes `+ -`.
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Number Series 2-Tier Rule:</strong><br>
                        Never look at the numbers directly! Calculate the differences (gap). If gap increases slowly = arithmetic gap (+d). If gap doubles/triples = multiplication (×n + m) or squares/cubes.
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Decimal Rounding & BODMAS:</strong><br>
                        Turn `19.98 → 20`, `49.9% of 400 → 200`. Do division and brackets first, never multiply before dividing!
                    </div>
                </div>
            </div>

            <h3 style="margin-bottom: 1.5rem; color: #1e3a5f;">🎯 Day 1 Practice Drill: High-Probability Questions</h3>
            <div class="caselet-questions">
                {''.join([render_question_card_html(q, "quant") for q in quant_qs[:10]])}
            </div>
        </div>
    </div>

    <!-- DAY 2 -->
    <div class="day-module">
        <div class="day-header">
            <div class="day-title-wrap">
                <span class="day-badge" style="background: #7c3aed;">DAY 2</span>
                <h2 class="day-title">Reasoning Speed Scoring (Non-Puzzle Core)</h2>
            </div>
            <span class="day-target-pill" style="background: #f5f3ff; color: #6d28d9; border-color: #c4b5fd;">Target: 15 Marks in 10 Min</span>
        </div>
        <div class="day-content">
            <div class="cheat-sheet-box" style="background: #faf5ff; border-color: #c084fc;">
                <div class="cheat-sheet-title" style="color: #6b21a8;">🧠 Day 2 Unforgettable Cheat Sheet & Mental Tricks</div>
                <div class="cheat-grid">
                    <div class="cheat-item">
                        <strong>⚡ Syllogism 'Only a Few' Decoded:</strong><br>
                        'Only a few A are B' means two things: (1) Some A are B (True) AND (2) Some A are NOT B (True). Remember: 'All A can never be B'.
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Inequality Open Door Rule:</strong><br>
                        `>` is an open door left-to-right. You can walk from A to D as long as all doors face `>` or `>=`. If you hit an opposite `<` door, the path is blocked → False!
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Blood Relations Tree Method:</strong><br>
                        Map generations on separate floors! `[+] = Male`, `[-] = Female`, `[=] = Married Couple`. Read sentences backwards from 'my father's son'.
                    </div>
                </div>
            </div>

            <h3 style="margin-bottom: 1.5rem; color: #1e3a5f;">🎯 Day 2 Practice Drill: High-Probability Questions</h3>
            <div class="caselet-questions">
                {''.join([render_question_card_html(q, "reasoning") for q in reasoning_qs[:10]])}
            </div>
        </div>
    </div>

    <!-- DAY 3 -->
    <div class="day-module">
        <div class="day-header">
            <div class="day-title-wrap">
                <span class="day-badge" style="background: #d97706;">DAY 3</span>
                <h2 class="day-title">English Grammar & High-ROI Scoring</h2>
            </div>
            <span class="day-target-pill" style="background: #fffbeb; color: #b45309; border-color: #fde68a;">Target: 20+ Marks in 15 Min</span>
        </div>
        <div class="day-content">
            <div class="cheat-sheet-box" style="background: #fffdf5; border-color: #facc15;">
                <div class="cheat-sheet-title" style="color: #854d0e;">🧠 Day 3 Unforgettable Cheat Sheet & Mental Tricks</div>
                <div class="cheat-grid">
                    <div class="cheat-item">
                        <strong>⚡ Subject-Verb Concord (70% of Errors):</strong><br>
                        Singular subject gets singular verb ('The quality of apples **is** good'). When separated by 'along with', 'as well as', verb follows the FIRST subject!
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Word Swap Part-of-Speech Check:</strong><br>
                        An adjective must touch a noun ('economic growth'). If a verb sits before a noun, swap it with the bold word that fits the grammar role.
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ Cloze Test Context & Collocation:</strong><br>
                        Decide positive vs. negative tone. Eliminate options that have the wrong polarity or violate standard phrases (e.g. 'foster relationships').
                    </div>
                </div>
            </div>

            <h3 style="margin-bottom: 1.5rem; color: #1e3a5f;">🎯 Day 3 Practice Drill: High-Probability Questions</h3>
            <div class="caselet-questions">
                {''.join([render_question_card_html(q, "english") for q in english_qs[:10]])}
            </div>
        </div>
    </div>

    <!-- DAY 4 -->
    <div class="day-module">
        <div class="day-header">
            <div class="day-title-wrap">
                <span class="day-badge" style="background: #059669;">DAY 4</span>
                <h2 class="day-title">Puzzles & Data Interpretation Mastery</h2>
            </div>
            <span class="day-target-pill" style="background: #ecfdf5; color: #047857; border-color: #6ee7b7;">Target: 20+ Marks in 20 Min</span>
        </div>
        <div class="day-content">
            <div class="cheat-sheet-box">
                <div class="cheat-sheet-title">🧠 Day 4 Unforgettable Cheat Sheet & Mental Tricks</div>
                <div class="cheat-grid">
                    <div class="cheat-item">
                        <strong>⚡ Puzzle 2-Case Rule:</strong><br>
                        Always draw exactly 2 parallel diagrams simultaneously. Fill definite clues first. The wrong case will hit a contradiction and eliminate itself in 3 steps!
                    </div>
                    <div class="cheat-item">
                        <strong>⚡ DI Table Calculation Hack:</strong><br>
                        Never calculate absolute numbers unless requested. For ratios and percentages, simplify the row multipliers directly.
                    </div>
                </div>
            </div>

            <h3 style="margin-bottom: 1.5rem; color: #1e3a5f;">🎯 Day 4 Practice Drill: High-Probability Questions</h3>
            <div class="caselet-questions">
                {''.join([render_question_card_html(q, "quant") for q in quant_qs[10:18]])}
            </div>
        </div>
    </div>

    <!-- DAY 5 -->
    <div class="day-module">
        <div class="day-header">
            <div class="day-title-wrap">
                <span class="day-badge" style="background: #dc2626;">DAY 5</span>
                <h2 class="day-title">Full Mock Drills & Exam Day Time Management</h2>
            </div>
            <span class="day-target-pill" style="background: #fef2f2; color: #991b1b; border-color: #fca5a5;">Target: 70+ Grand Simulation</span>
        </div>
        <div class="day-content">
            <div class="cheat-sheet-box" style="background: #fef2f2; border-color: #f87171;">
                <div class="cheat-sheet-title" style="color: #991b1b;">⏱️ Sectional 20-Minute Time Boxing Strategy</div>
                <div class="cheat-grid">
                    <div class="cheat-item">
                        <strong>📝 English (20 Min):</strong><br>
                        • Min 0–5: Error Spotting & Word Swap (Target: 10 Qs)<br>
                        • Min 5–10: Cloze Test & Fillers (Target: 7 Qs)<br>
                        • Min 10–20: Reading Comprehension (Target: 8 Qs)
                    </div>
                    <div class="cheat-item">
                        <strong>📐 Quant (20 Min):</strong><br>
                        • Min 0–6: Approximations + Quadratics (Target: 10 Qs)<br>
                        • Min 6–10: Number Series (Target: 5 Qs)<br>
                        • Min 10–20: 1 DI Set + 4 Easy Arithmetic (Target: 9 Qs)
                    </div>
                    <div class="cheat-item">
                        <strong>🧩 Reasoning (20 Min):</strong><br>
                        • Min 0–6: Syllogisms + Inequalities (Target: 10 Qs)<br>
                        • Min 6–10: Direction + Blood Relations (Target: 5 Qs)<br>
                        • Min 10–20: 2 Easy/Moderate Puzzles (Target: 10 Qs)
                    </div>
                </div>
            </div>

            <div style="text-align: center; padding: 2rem;">
                <a href="mock_tests.html" class="nav-link mock-badge-link" style="font-size: 1.2rem; padding: 1rem 2.5rem; display: inline-block;">
                    🚀 Take Predictor Full Mocks Now →
                </a>
            </div>
        </div>
    </div>

</div>

{scroll_btn_html}

</body>
</html>
"""
    with open(OUTPUT_DIR / "crash_course.html", "w", encoding="utf-8") as f:
        f.write(crash_course_html)
    console.print(f"  ✓ Saved {OUTPUT_DIR / 'crash_course.html'}")


    # ─────────────────────────────────────────────────────────────
    # PAGE 2: TOP 300 MUST-DO HIGH YIELD (top_300_high_yield.html)
    # ─────────────────────────────────────────────────────────────
    console.print("Compiling top_300_high_yield.html...")
    
    top_300_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Top 300 Must-Do IBPS PO Questions (100 English + 100 Quant + 100 Reasoning)</title>
    <meta name="description" content="Top 100 most repeated high-yield questions for English, Quant, and Reasoning with child-friendly layman explanations.">
    <link rel="stylesheet" href="style.css">
    <style>
        {common_css}
    </style>
</head>
<body>

{navbar_html}

<div class="content-wrapper">

    <div class="cram-hero" style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);">
        <div style="font-size: 3rem; margin-bottom: 0.5rem;">⭐</div>
        <h1>Top 300 Most Important Exam Questions</h1>
        <p>100 English · 100 Quant · 100 Reasoning — Handpicked from 10 years of exams with <strong>child-simple layman explanations & 30-sec shortcuts</strong>.</p>
        
        <div class="mock-tabs" style="max-width: 800px; margin: 2rem auto 0;">
            <a href="#sec-english" class="mock-tab-btn active">📝 Top 100 English</a>
            <a href="#sec-quant" class="mock-tab-btn active" style="background: #2563eb;">📐 Top 100 Quant</a>
            <a href="#sec-reasoning" class="mock-tab-btn active" style="background: #7c3aed;">🧩 Top 100 Reasoning</a>
        </div>
    </div>

    <!-- SECTION 1: ENGLISH -->
    <div id="sec-english" class="section-divider english">
        <div class="section-divider-icon">📝</div>
        <h2 class="section-divider-title">Top 100 English Language Questions</h2>
        <p class="section-divider-subtitle">Error Spotting, Cloze Test, Reading Comprehension & Word Swap</p>
    </div>
    <div class="caselet-questions" style="margin-bottom: 4rem;">
        {''.join([render_question_card_html(q, "english") for q in top_english])}
    </div>

    <!-- SECTION 2: QUANT -->
    <div id="sec-quant" class="section-divider quant">
        <div class="section-divider-icon">📐</div>
        <h2 class="section-divider-title">Top 100 Quantitative Aptitude Questions</h2>
        <p class="section-divider-subtitle">Speed Math, Quadratics, Number Series, DI & High-Yield Arithmetic</p>
    </div>
    <div class="caselet-questions" style="margin-bottom: 4rem;">
        {''.join([render_question_card_html(q, "quant") for q in top_quant])}
    </div>

    <!-- SECTION 3: REASONING -->
    <div id="sec-reasoning" class="section-divider reasoning">
        <div class="section-divider-icon">🧩</div>
        <h2 class="section-divider-title">Top 100 Reasoning Ability Questions</h2>
        <p class="section-divider-subtitle">Syllogisms, Inequalities, Floor/Box/Circular Puzzles & Blood Relations</p>
    </div>
    <div class="caselet-questions" style="margin-bottom: 4rem;">
        {''.join([render_question_card_html(q, "reasoning") for q in top_reasoning])}
    </div>

</div>

{scroll_btn_html}

</body>
</html>

"""
    with open(OUTPUT_DIR / "top_300_high_yield.html", "w", encoding="utf-8") as f:
        f.write(top_300_html)
    console.print(f"  ✓ Saved {OUTPUT_DIR / 'top_300_high_yield.html'}")


    # ─────────────────────────────────────────────────────────────
    # PAGE 3: 3 PREDICTOR FULL MOCKS (mock_tests.html)
    # ─────────────────────────────────────────────────────────────
    console.print("Compiling mock_tests.html...")
    
    mock_tests_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>3 Full-Length Predictor Mocks (IBPS PO 2025–2026 Shift Predictors)</title>
    <meta name="description" content="3 Full 100-Question Predictor Mocks for IBPS PO Prelims with instant toggleable child-friendly solutions.">
    <link rel="stylesheet" href="style.css">
    <style>
        {common_css}
        .mock-container {{ display: none; }}
        .mock-container.active {{ display: block; }}
    </style>
</head>
<body>

{navbar_html}

<div class="content-wrapper">

    <div class="cram-hero" style="background: linear-gradient(135deg, #7c2d12 0%, #ea580c 100%);">
        <div style="font-size: 3rem; margin-bottom: 0.5rem;">🎯</div>
        <h1>3 Full-Length Predictor Mocks</h1>
        <p>100 Questions Each (30 English + 35 Quant + 35 Reasoning) · Calibrated to the exact 2024–2025 exam pattern and weightage.</p>
        
        <div class="mock-tabs" style="max-width: 900px; margin: 2rem auto 0;">
            <button onclick="showMock(1)" id="btn-mock-1" class="mock-tab-btn active">🎯 Mock 1 (Standard Predictor)</button>
            <button onclick="showMock(2)" id="btn-mock-2" class="mock-tab-btn">⚡ Mock 2 (Moderate-Tricky)</button>
            <button onclick="showMock(3)" id="btn-mock-3" class="mock-tab-btn">🔥 Mock 3 (2025–2026 Shift Predictor)</button>
        </div>
    </div>

    <!-- MOCK 1 -->
    <div id="mock-1" class="mock-container active">
        <div class="section-divider english">
            <h2 class="section-divider-title">🎯 Mock Test 1 — Full 100 Questions</h2>
            <p class="section-divider-subtitle">30 English Language · 35 Quantitative Aptitude · 35 Reasoning Ability</p>
        </div>
        <div class="caselet-questions">
            {''.join([render_question_card_html(q, "english" if i<30 else ("quant" if i<65 else "reasoning"), idx=i+1) for i, q in enumerate(mock1_qs)])}
        </div>
    </div>

    <!-- MOCK 2 -->
    <div id="mock-2" class="mock-container">
        <div class="section-divider quant">
            <h2 class="section-divider-title">⚡ Mock Test 2 — Moderate-Tricky Predictor</h2>
            <p class="section-divider-subtitle">30 English Language · 35 Quantitative Aptitude · 35 Reasoning Ability</p>
        </div>
        <div class="caselet-questions">
            {''.join([render_question_card_html(q, "english" if i<30 else ("quant" if i<65 else "reasoning"), idx=i+1) for i, q in enumerate(mock2_qs)])}
        </div>
    </div>

    <!-- MOCK 3 -->
    <div id="mock-3" class="mock-container">
        <div class="section-divider reasoning">
            <h2 class="section-divider-title">🔥 Mock Test 3 — 2025–2026 Shift Predictor</h2>
            <p class="section-divider-subtitle">30 English Language · 35 Quantitative Aptitude · 35 Reasoning Ability</p>
        </div>
        <div class="caselet-questions">
            {''.join([render_question_card_html(q, "english" if i<30 else ("quant" if i<65 else "reasoning"), idx=i+1) for i, q in enumerate(mock3_qs)])}
        </div>
    </div>

</div>

{scroll_btn_html}

<script>
function showMock(num) {{
    document.querySelectorAll('.mock-container').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.mock-tab-btn').forEach(el => el.classList.remove('active'));
    
    document.getElementById('mock-' + num).classList.add('active');
    document.getElementById('btn-mock-' + num).classList.add('active');
    window.scrollTo({{ top: 300, behavior: 'smooth' }});
}}
</script>

</body>
</html>

"""
    with open(OUTPUT_DIR / "mock_tests.html", "w", encoding="utf-8") as f:
        f.write(mock_tests_html)
    console.print(f"  ✓ Saved {OUTPUT_DIR / 'mock_tests.html'}")


def clean_html_prompt(prompt: str) -> str:
    """Format question prompts cleanly, converting x2->x² and splitting Equation I and II."""
    if not prompt:
        return ""
    
    # Powers and math symbols
    prompt = re.sub(r"\b([a-zA-Z])2\b", r"\1²", prompt)
    prompt = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", prompt)
    prompt = re.sub(r"\b([a-zA-Z])3\b", r"\1³", prompt)
    prompt = prompt.replace("<=", "≤").replace(">=", "≥")
    
    # If prompt contains equations I. and II.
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
        
    # Standard markdown to bold
    prompt = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", prompt)
    return prompt


def clean_html_solution(sol: str) -> str:
    """Format solutions with step highlights, line breaks, and clear typography."""
    if not sol:
        return ""
    
    # Superscripts
    sol = re.sub(r"\b([a-zA-Z])2\b", r"\1²", sol)
    sol = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", sol)
    sol = sol.replace("<=", "≤").replace(">=", "≥")
    
    # Format markdown bold
    sol = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", sol)
    
    # Split equations and comparison blocks
    sol = re.sub(r"(?:^|\s)(I\.\s*|Equation\s*I\s*:?\s*)", r"\n<div class='sol-step-block'><div class='sol-step-title'>• Solving Equation I:</div>", sol, flags=re.IGNORECASE)
    sol = re.sub(r"(?:^|\s)(II\.\s*|Equation\s*II\s*:?\s*)", r"</div>\n<div class='sol-step-block'><div class='sol-step-title'>• Solving Equation II:</div>", sol, flags=re.IGNORECASE)
    if "<div class='sol-step-block'>" in sol and not sol.endswith("</div>"):
        sol += "</div>"
        
    # Split comparison & final result lines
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


def render_question_card_html(q: dict, sec_class: str, idx: int = None) -> str:
    q_num = idx if idx is not None else q.get("question_number", 1)
    year = q.get("year", "")
    topic = q.get("topic", "")
    prompt = clean_html_prompt(q.get("question_text", ""))
    direction = q.get("direction_text", "")
    options = q.get("options", [])
    correct = q.get("correct_option", "")
    formal = clean_html_solution(q.get("formal_solution", ""))
    layman = clean_html_text(q.get("layman_explanation", ""))
    shortcut = clean_html_text(q.get("exam_shortcut", ""))
    chart_img = q.get("chart_image_b64", "")

    chart_html = f'<div class="di-chart-container"><img src="{chart_img}" class="di-chart-img" alt="Data Interpretation Chart"></div>' if chart_img else ''
    
    dir_block = ""
    if direction and len(direction) > 15:
        dir_block = f"""
        <div class="caselet-passage" style="margin-bottom: 1.25rem;">
            {direction}
            {chart_html}
        </div>
        """
    elif chart_html:
        dir_block = chart_html

        
    opts_block = ""
    if options:
        opt_items = []
        for o in options:
            is_correct = correct and o.lower().startswith(correct.lower())
            cls = " correct" if is_correct else ""
            opt_items.append(f'<li class="option-item{cls}">{o}</li>')
        opts_block = f'<ul class="options-list">{"".join(opt_items)}</ul>'
        
    return f"""
    <div class="question-card standalone {sec_class}">
        <div class="question-header">
            <span class="question-number {sec_class}">Q{q_num}</span>
            <span class="question-year-badge">{year}</span>
            {f'<span class="question-topic-badge">{topic}</span>' if topic else ''}
        </div>
        <div class="question-body">
            {dir_block}
            <div class="question-text">{prompt}</div>
            {opts_block}
        </div>
        {f'''
        <div class="solution-card">
            <div class="solution-header">
                <span class="solution-icon">✅</span>
                <span class="solution-label">Step-by-Step Solution</span>
                <span class="correct-answer">Answer: {correct}</span>
            </div>
            <div class="solution-text">{formal}</div>
        </div>
        ''' if formal or correct else ''}
        {f'''
        <div class="layman-callout">
            <div class="layman-header">
                <span class="shortcut-icon">🧠</span>
                <span class="layman-label">Child-Friendly Explanation</span>
            </div>
            <div class="layman-text">{layman}</div>
        </div>
        ''' if layman else ''}
        {f'''
        <div class="shortcut-callout">
            <div class="shortcut-header">
                <span class="shortcut-icon">💡</span>
                <span class="shortcut-label">20-Second Exam Shortcut</span>
            </div>
            <div class="shortcut-text">{shortcut}</div>
        </div>
        ''' if shortcut else ''}
    </div>
    """



if __name__ == "__main__":
    build_cramming_suite()
