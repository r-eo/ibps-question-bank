import json
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

with open("ibps_pipeline/intermediate/enriched_questions.json", "r", encoding="utf-8") as f:
    data = json.load(f)

questions = data.get("questions", [])
print(f"Total Enriched Questions: {len(questions)}")

# Audit sample indices
sample_indices = [0, 50, 150, 300, 450, 600, 800, 1000, 1200, 1400]

for idx in sample_indices:
    if idx < len(questions):
        q = questions[idx]
        print("\n" + "="*80)
        print(f"[Sample #{idx}] {q['year']} | Q{q['question_number']} | Section: {q['section']} | Topic: {q['topic']}")
        if q.get('direction_text'):
            print(f"\n--- PASSAGE / PUZZLE / TABLE CONTEXT ---\n{q['direction_text'][:350]}...")
        print(f"\n--- QUESTION PROMPT ---\n{q['question_text']}")
        print(f"\n--- OPTIONS ---\n" + "\n".join(q['options']))
        print(f"\n--- OFFICIAL ANSWER ---: {q['correct_option']}")
        print(f"\n--- FORMAL SOLUTION ---\n{q['formal_solution'][:350]}")
        print(f"\n--- 30-SEC SHORTCUT ---\n{q['exam_shortcut']}")
