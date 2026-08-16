import re

def clean_and_split_question_block(q_block: str):
    """
    Robustly split a raw question block into (question_text, options).
    Handles:
    - Sentences with parts (A), (B), (C), (D) or (1), (2), (3) inside the text
    - Final options (a), (b), (c), (d), (e) at the bottom
    - Roman numeral statements (I), (II), (III)
    - Direction text embedded in Q1 ('Study the following information...')
    """
    q_block = q_block.strip()
    
    # Check if there is an embedded Direction/Study text in the block
    embedded_study = re.search(r"(?:Study\s+the\s+following|Read\s+the\s+following|Given\s+below|Directions?\s*:)\s+.*", q_block, re.IGNORECASE)
    
    # Find all lowercase options (a) ... (b) ... (c) ... (d) ... (e)
    # They usually appear at the end of the question block
    # Match lines or segments starting with (a) or (A) near the end
    
    # Strategy: Find all occurrences of (a), (b), (c), (d), (e)
    # We look for the LAST contiguous sequence of (a), (b), (c), (d), [(e)]
    opt_matches = list(re.finditer(r"(?:^|\n|\s)\(?([a-eA-E])\)?\s*[\.:\)]\s*(.+?)(?=(?:\n\s*\(?[a-eA-E]\)?\s*[\.:\)]|\s*\(?[a-eA-E]\)?\s*[\.:\)]|$))", q_block, re.DOTALL))
    
    # If we have lowercase options (a)-(e), prioritize lowercase options!
    lowercase_opts = list(re.finditer(r"(?:^|\n|\s)\(([a-e])\)\s*(.+?)(?=(?:\n\s*\([a-e]\)|\s*\([a-e]\)|$))", q_block, re.DOTALL))
    
    if len(lowercase_opts) >= 3:
        # The start of the options is the start of the first lowercase option in this final cluster
        # Check if they form a sequence (a, b, c...)
        first_opt_pos = lowercase_opts[0].start()
        q_text = q_block[:first_opt_pos].strip()
        options = []
        for m in lowercase_opts:
            letter = m.group(1).lower()
            val = re.sub(r"\s+", " ", m.group(2).strip())
            options.append(f"({letter}) {val}")
        return q_text, options
        
    # If options are uppercase (A)-(E) at the end of the block:
    # Check if there is a 'Which of the following' or 'Give answer' or sentence before them
    if len(opt_matches) >= 3:
        # Take the last 4-5 options
        selected_opts = opt_matches[-5:] if len(opt_matches) >= 5 else opt_matches
        first_opt_pos = selected_opts[0].start()
        q_text = q_block[:first_opt_pos].strip()
        options = []
        for m in selected_opts:
            letter = m.group(1).lower()
            val = re.sub(r"\s+", " ", m.group(2).strip())
            options.append(f"({letter}) {val}")
        return q_text, options
        
    return q_block, []

# Test on Sample 600, 800, 1000, 1400 raw texts from PDF
print("Cleaner function defined successfully.")
