import re

sample_text = """Read the following passage carefully 
and answer the questions given below it. Certain words 
are printed in bold to help you locate them while 
answering some of the questions. 
Globalization is the objective trend of economic 
development in the world today, featured by free flow 
and optimized allocation of capital, technology, 
information and service in the global context. It is the 
inevitable result of the development of productive 
forces and advances of science and technology, 
especially the revolution of information technology 
since the 1980s and 1990s. 
 
The influence of globalization on countries at different 
stages of development is entirely different. The 
"dividends" derived from globalization are not fairly 
distributed. The developed countries have apparent 
advantages in capital, technology, human resources 
and administrative expertise and in setting the "rules of 
the game". They are usually the biggest beneficiaries of 
globalization. The developing countries on the other 
hand are on the whole in an unfavorably position."""

def format_clean_prose(text: str) -> str:
    """
    Convert 2-column PDF line wrapped text into clean, flowing paragraphs
    while preserving actual paragraph breaks, tables, and numbered/bulleted lists.
    """
    if not text:
        return ""
    
    # Split into raw paragraphs by double newlines
    paragraphs = re.split(r"\n\s*\n", text)
    cleaned_paras = []
    
    for p in paragraphs:
        lines = [line.strip() for line in p.split("\n") if line.strip()]
        if not lines:
            continue
            
        # Check if this paragraph is a table or list
        is_table_or_list = any(
            re.match(r"^(\([a-zA-Z0-9]+\)|\[[a-zA-Z0-9]+\]|\d+[\.\)]|[A-Z]\s*[:\|]|\b(?:Shops?|Cities|Persons?|Months?|Years?|Items?|Days?)\b|.*\|.*)", line)
            for line in lines
        )
        
        if is_table_or_list:
            # Preserve line breaks for tables and bullet lists
            cleaned_paras.append("\n".join(lines))
        else:
            # Join wrapped lines into smooth paragraph text
            joined = " ".join(lines)
            joined = re.sub(r"\s+", " ", joined)
            cleaned_paras.append(joined)
            
    return "\n\n".join(cleaned_paras)

print("=== CLEANED PROSE ===")
cleaned = format_clean_prose(sample_text)
print(cleaned)
