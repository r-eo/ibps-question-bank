import json

with open("ibps_pipeline/intermediate/enriched_questions.json", "r", encoding="utf-8") as f:
    data = json.load(f)

qs_2016 = [q for q in data.get("questions", []) if "2016" in q.get("year", "")]
print(f"Total 2016 questions: {len(qs_2016)}")

for q in qs_2016[:15]:
    print(f"Q{q['question_number']} | Section: {q['section']} | Topic: {q['topic']} | File: {q.get('source_file', 'N/A')}")
    print(f"  Prompt: {q['question_text'][:80]}...")
    if q.get('direction_text'):
        print(f"  Direction: {q['direction_text'][:80]}...")
