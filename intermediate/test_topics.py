"""
Topic classifier and cleaner test for all extracted questions.
"""
import json
import re
from pathlib import Path
from collections import Counter

raw_file = Path("intermediate/parsed_raw.json")
with open(raw_file, "r", encoding="utf-8") as f:
    questions = json.load(f)

def classify_topic(section: str, q_text: str, dir_text: str, options: list[str]) -> str:
    combined = f"{dir_text} {q_text} {' '.join(options)}".lower()
    
    if section == "English Language":
        if any(k in combined for k in ["read the following passage", "read the passage", "passage carefully", "according to the passage", "author", "synonym", "antonym", "inferred from the passage"]):
            return "Reading Comprehension"
        elif any(k in combined for k in ["cloze", "best fits in blank", "blank d", "blank (a)", "blank a", "denoted by a letter"]):
            return "Cloze Test"
        elif any(k in combined for k in ["error", "grammatically correct", "grammatically incorrect", "spot the error", "no error", "contains an error"]):
            return "Error Spotting"
        elif any(k in combined for k in ["rearrangement", "first sentence", "last sentence", "proper sequence", "parajumble", "coherent paragraph"]):
            return "Para Jumbles"
        elif any(k in combined for k in ["interchange", "word swap", "bold words", "words are highlighted", "rearranged to make"]):
            return "Word Interchange"
        elif any(k in combined for k in ["fill in the blank", "filler", "single blank", "double blank"]):
            return "Fill in the Blanks"
        elif any(k in combined for k in ["phrase replacement", "bold phrase", "no correction required", "improvement"]):
            return "Phrase Replacement"
        elif any(k in combined for k in ["idiom", "phrases", "idiomatic"]):
            return "Idioms & Phrases"
        elif any(k in combined for k in ["column 1", "column 2", "match the column"]):
            return "Column Matching"
        return "Grammar & Vocabulary"
        
    elif section == "Quantitative Aptitude":
        if any(k in combined for k in ["table", "graph", "chart", "line graph", "bar graph", "pie chart", "data interpretation", "caselet", "given below shows", "data given"]):
            return "Data Interpretation"
        elif any(k in combined for k in ["wrong number", "missing number", "series", "number series", "what will come in the place of question mark (?) in the following number series", "what will come in place of (?)"]):
            return "Number Series"
        elif any(k in combined for k in ["x2", "y2", "x^2", "y^2", "quadratic", "two equations (i) and (ii)", "solve both equations", "establish relation"]):
            return "Quadratic Equation"
        elif any(k in combined for k in ["approximate value", "approximation", "simplification", "find the approximate", "value of (?) in following"]):
            return "Simplification & Approximation"
        elif any(k in combined for k in ["speed", "distance", "train", "boat", "stream", "km/hr"]):
            return "Time, Speed & Distance"
        elif any(k in combined for k in ["efficiency", "work", "pipe", "cistern", "tank", "days to complete"]):
            return "Time & Work"
        elif any(k in combined for k in ["interest", "simple interest", "compound interest", "p.a.", "sum of money"]):
            return "Simple & Compound Interest"
        elif any(k in combined for k in ["cost price", "selling price", "profit", "loss", "discount", "marked price", "markup"]):
            return "Profit & Loss"
        elif any(k in combined for k in ["ratio", "proportion", "divided between"]):
            return "Ratio & Proportion"
        elif any(k in combined for k in ["mixture", "alligation", "milk and water", "solution"]):
            return "Mixture & Alligation"
        elif any(k in combined for k in ["probability", "dice", "cards", "balls", "permutation", "combination"]):
            return "Probability & P&C"
        elif any(k in combined for k in ["cylinder", "cone", "sphere", "radius", "perimeter", "area", "volume", "rectangle"]):
            return "Mensuration"
        elif any(k in combined for k in ["age of", "years ago", "years hence", "average age", "average of"]):
            return "Ages & Averages"
        elif any(k in combined for k in ["invested", "partnership", "shares"]):
            return "Partnership"
        return "Arithmetic Word Problems"
        
    elif section == "Reasoning Ability":
        if any(k in combined for k in ["circle", "circular table", "facing centre", "facing center", "facing outside", "square table", "facing north and south"]):
            return "Circular / Square Seating"
        elif any(k in combined for k in ["row", "parallel rows", "linear", "sitting in a line", "facing north", "facing south", "certain number of persons"]):
            return "Linear Seating Arrangement"
        elif any(k in combined for k in ["floor", "flat", "storey building", "box", "boxes", "shelves", "days of the week", "months", "departments", "designation", "general manager", "senior manager"]):
            return "Puzzles (Floor / Box / Day)"
        elif any(k in combined for k in ["syllogism", "only a few", "all gate are", "some ", "no ", "conclusion", "is a possibility"]):
            return "Syllogism"
        elif any(k in combined for k in ["statements:", "conclusions:", ">", "<", "<=", ">="]) and ("<" in combined or ">" in combined):
            return "Inequality"
        elif any(k in combined for k in ["code", "coded as", "code language", "symbol"]):
            return "Coding-Decoding"
        elif any(k in combined for k in ["father", "mother", "sister", "brother", "daughter", "son", "wife", "husband", "family members"]):
            return "Blood Relations"
        elif any(k in combined for k in ["direction", "distance", "walks", "turns right", "turns left", "north", "south", "east", "west", "meter towards"]):
            return "Direction Sense"
        elif any(k in combined for k in ["order", "ranking", "tallest", "heaviest", "shortest", "ranked", "from top", "from bottom"]):
            return "Order & Ranking"
        elif any(k in combined for k in ["pairs of letters", "alphabetical order", "meaningful word", "vowels", "consonants", "digits are rearranged"]):
            return "Alphanumeric & Word Series"
        elif any(k in combined for k in ["input", "step i", "step ii", "machine"]):
            return "Input-Output"
        return "Logical Reasoning"
        
    return "General Section"

topics = Counter()
for q in questions:
    t = classify_topic(q.get("section", ""), q.get("question_text", ""), q.get("direction_text", ""), q.get("options", []))
    topics[f"{q.get('section')} -> {t}"] += 1

print("\n--- Classified Topics Summary ---")
for t, c in sorted(topics.items()):
    print(f"  {t:<50}: {c}")
