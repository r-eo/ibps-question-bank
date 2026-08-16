import re

def format_readable_math_and_solution(text: str) -> str:
    """
    Format raw math equations and mashed solutions into clean, beautiful HTML.
    """
    if not text:
        return ""
    
    # 1. Superscripts for powers (x2 -> x², y2 -> y², etc.)
    text = re.sub(r"\b([a-zA-Z])2\b", r"\1²", text)
    text = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", text)
    text = re.sub(r"\b([a-zA-Z])3\b", r"\1³", text)
    
    # 2. Format Equation I and II on separate lines
    text = re.sub(r"(?:^|\s)(I\.\s*|Equation\s*I\s*:?\s*)", r"\n<div class='eq-row'><strong>Equation I:</strong> ", text, flags=re.IGNORECASE)
    text = re.sub(r"(?:^|\s)(II\.\s*|Equation\s*II\s*:?\s*)", r"</div>\n<div class='eq-row'><strong>Equation II:</strong> ", text, flags=re.IGNORECASE)
    if "<div class='eq-row'>" in text and not text.endswith("</div>"):
        text += "</div>"
        
    # 3. Clean up common math solution separators
    text = text.replace(" & ", ", ")
    text = re.sub(r"\s*=>\s*", " ➔ ", text)
    text = re.sub(r"\s*->\s*", " ➔ ", text)
    
    # 4. Break long calculation chains into clean lines
    text = re.sub(r"(?<=\d)\s+(?=(?:x\s*=|y\s*=|So,\s*|Hence,\s*|Therefore,\s*|Comparing|Relation|Roots?:))", r"\n• ", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\))\s+(?=(?:\([a-zA-Z0-9\s\-\+]+\)\s*=|\(5y|\(x|\(y))", r"\n➔ ", text)
    
    # 5. Format Markdown **bold** to <strong>
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    
    # 6. Convert newlines to clean HTML breaks
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "<br>".join(lines)

def format_readable_prompt(prompt: str) -> str:
    """Format question prompts so Equation I & II are prominent."""
    if not prompt:
        return ""
    
    # Superscripts
    prompt = re.sub(r"\b([a-zA-Z])2\b", r"\1²", prompt)
    prompt = re.sub(r"\b([a-zA-Z])\^2\b", r"\1²", prompt)
    
    # If question contains I. and II. equations, wrap in styled equation box
    if re.search(r"\bI\..*?\bII\.", prompt):
        parts = re.split(r"(?=\bI\.)", prompt, maxsplit=1)
        intro = parts[0].strip()
        eqs = parts[1].strip() if len(parts) > 1 else ""
        
        # Split I. and II.
        m_eq = re.split(r"(?=\bII\.)", eqs)
        eq1 = m_eq[0].strip() if len(m_eq) > 0 else ""
        eq2 = m_eq[1].strip() if len(m_eq) > 1 else ""
        
        return f"""
        <div class="prompt-intro">{intro}</div>
        <div class="math-equation-card">
            <div class="eq-item"><span class="eq-tag">I</span> <span class="eq-math">{eq1.replace('I.', '').strip()}</span></div>
            <div class="eq-item"><span class="eq-tag">II</span> <span class="eq-math">{eq2.replace('II.', '').strip()}</span></div>
        </div>
        """
        
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", prompt)

# Test on Sample Q66
raw_prompt = "I. x2 - 10x+24 = 0 II. 5y2 - 16y + 12 = 0"
raw_sol = "I. x2 -6x - 4x + 24 = 0 x(x-6) - 4(x-6) = 0 (x-4) (x-6) =0 x = 4 & 6 II. 5y2 -10y - 6y + 12 = 0 5y(y-2) - 6(y-2)=0 (5y -6) (y-2) = 0 y = 6/5 & 2 y = 1.2 & 2 x y Relation 4 1.2 x > y 4 2 x > y 6 1.2 x > y 6 2 x > y So, x>y"

print("=== FORMATTED PROMPT ===")
print(format_readable_prompt(raw_prompt))
print("\n=== FORMATTED SOLUTION ===")
print(format_readable_math_and_solution(raw_sol))
