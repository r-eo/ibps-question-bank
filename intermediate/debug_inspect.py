import json
import fitz

with open("ibps_pipeline/intermediate/parsed_raw.json", "r", encoding="utf-8") as f:
    qs = json.load(f)

print(f"Total Questions in parsed_raw: {len(qs)}")

for idx in [0, 1, 2, 10, 35, 36, 65, 66, 100, 101, 102, 200, 300, 500, 800]:
    if idx < len(qs):
        q = qs[idx]
        print("="*80)
        print(f"Index {idx} | File: {q.get('source_file')} | Year: {q.get('year')} | Q{q.get('question_number')}")
        print(f"Section: {q.get('section')} | Topic: {q.get('topic')}")
        print(f"Direction Context: {q.get('direction_text')[:180] if q.get('direction_text') else 'None'}")
        print(f"Question Text: {q.get('question_text')}")
        print(f"Options: {q.get('options')}")
        print(f"Correct Option: {q.get('correct_option')}")
        print(f"Solution Text: {q.get('solution_text')[:250] if q.get('solution_text') else 'None'}")
