import fitz
import re
import json
from pathlib import Path

files = sorted(Path('.').glob('*.pdf'))
report = []

for f in files:
    doc = fitz.open(f)
    info = {'file': f.name, 'pages': len(doc)}
    all_text = '\n'.join([doc[i].get_text() for i in range(len(doc))])
    
    q_nums = [int(m) for m in re.findall(r'(?:^|\n)\s*Q\.?\s*(\d+)', all_text)]
    sol_nums = [int(m) for m in re.findall(r'(?:^|\n)\s*S(\d+)\.\s*Ans', all_text, re.I)]
    ans_key_matches = re.findall(r'(\d+)\.\s*\(([a-eA-E])\)', all_text)
    
    info['q_count'] = len(set(q_nums))
    info['q_range'] = f"{min(q_nums)}-{max(q_nums)}" if q_nums else "None"
    info['sol_count'] = len(set(sol_nums))
    info['sol_range'] = f"{min(sol_nums)}-{max(sol_nums)}" if sol_nums else "None"
    info['ans_key_count'] = len(ans_key_matches)
    
    # Detect where solutions start
    sol_start_page = None
    for p_no in range(len(doc)):
        p_text = doc[p_no].get_text()
        if re.search(r'(?:^|\n)\s*(?:S1\.\s*Ans|Solutions?\s*\(\d+-\d+\)|Answers?\s*&\s*Solutions?|1\.\s*\([a-e]\)\s+2\.\s*\([a-e]\))', p_text, re.I):
            sol_start_page = p_no + 1
            break
    info['sol_start_page'] = sol_start_page
    report.append(info)

print(f"{'Filename':<55} | Pages | Qs (Range)      | Sols (Range)    | AnsKey | SolPage")
print("-" * 115)
for r in report:
    print(f"{r['file']:<55} | {r['pages']:5d} | {r['q_count']:3d} ({r['q_range']:<10}) | {r['sol_count']:3d} ({r['sol_range']:<10}) | {r['ans_key_count']:6d} | {str(r['sol_start_page']):<7}")
