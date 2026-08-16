"""
Verification script: Thoroughly check question texts, options, answers, and solutions.
"""
import json
from collections import Counter
from pathlib import Path

raw_file = Path("intermediate/parsed_raw.json")
with open(raw_file, "r", encoding="utf-8") as f:
    questions = json.load(f)

print(f"Total Questions: {len(questions)}")

# Stats
sections = Counter(q.get("section") for q in questions)
years = Counter(q.get("year") for q in questions)
with_sol = sum(1 for q in questions if q.get("correct_option") or q.get("solution_text"))
with_opt = sum(1 for q in questions if q.get("options"))

print("\n--- Sections ---")
for s, c in sections.items():
    print(f"  {s}: {c}")

print("\n--- Years ---")
for y, c in sorted(years.items()):
    print(f"  {y}: {c}")

print(f"\nWith Solution / Answer: {with_sol} / {len(questions)} ({with_sol/len(questions)*100:.1f}%)")
print(f"With Options: {with_opt} / {len(questions)} ({with_opt/len(questions)*100:.1f}%)")

# Sample checks
print("\n" + "="*80)
print("SAMPLE AUDIT: Checking 5 random questions from different years & sections:")
print("="*80)

samples_to_check = [0, 150, 400, 750, 1100, 1400]
for idx in samples_to_check:
    if idx < len(questions):
        q = questions[idx]
        print(f"\n[Sample #{idx}] {q.get('year')} | Q{q.get('question_number')} | Section: {q.get('section')}")
        if q.get('direction_text'):
            print(f"  Passage/Direction: {q.get('direction_text')[:120]}...")
        print(f"  Question: {q.get('question_text')[:180]}")
        print(f"  Options: {q.get('options')[:3]} ... (Total: {len(q.get('options', []))})")
        print(f"  Correct Answer: {q.get('correct_option')}")
        print(f"  Solution Snippet: {q.get('solution_text', '')[:160]}")
