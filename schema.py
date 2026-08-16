"""
schema.py — Pydantic data models for the IBPS PO pipeline.

Defines strict validation schemas for questions, sections, and the full question bank.
"""

from __future__ import annotations

import hashlib
import uuid
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class Section(str, Enum):
    """Exam sections in IBPS PO papers."""
    QUANTITATIVE_APTITUDE = "Quantitative Aptitude"
    REASONING_ABILITY = "Reasoning Ability"
    ENGLISH_LANGUAGE = "English Language"
    GENERAL_AWARENESS = "General / Banking Awareness"
    UNKNOWN = "Unknown"


# Common topic classifications per section
SECTION_TOPICS = {
    Section.QUANTITATIVE_APTITUDE: [
        "Number Series", "Simplification", "Approximation",
        "Quadratic Equation", "Data Interpretation", "Arithmetic",
        "Percentage", "Profit & Loss", "Time & Work",
        "Time Speed Distance", "Ratio & Proportion", "Average",
        "Mixture & Alligation", "Probability", "Permutation & Combination",
        "Mensuration", "Data Sufficiency", "Inequality",
    ],
    Section.REASONING_ABILITY: [
        "Seating Arrangement", "Puzzle", "Syllogism",
        "Blood Relation", "Direction Sense", "Coding-Decoding",
        "Inequality", "Input-Output", "Alphanumeric Series",
        "Order & Ranking", "Data Sufficiency", "Verbal Reasoning",
        "Machine Input-Output", "Logical Reasoning",
    ],
    Section.ENGLISH_LANGUAGE: [
        "Reading Comprehension", "Cloze Test", "Error Spotting",
        "Sentence Rearrangement", "Fill in the Blanks",
        "Word Interchange", "Phrase Replacement", "Vocabulary",
        "Para Jumbles", "Sentence Completion", "Idioms & Phrases",
        "Column Matching", "Grammar",
    ],
    Section.GENERAL_AWARENESS: [
        "Current Affairs", "Banking Awareness", "Financial Awareness",
        "Static GK", "Economy", "Insurance",
    ],
}


class RawQuestion(BaseModel):
    """A question as extracted from the PDF, before enrichment."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    source_file: str = ""
    year: str = ""
    exam_type: str = ""  # "Prelims", "Mains", "Prelims Shift 1", etc.
    question_number: int = 0
    section: Section = Section.UNKNOWN
    topic: str = ""
    direction_text: str = ""  # Passage/puzzle context shared across a group
    question_text: str = ""
    options: list[str] = Field(default_factory=list)
    correct_option: str = ""
    solution_text: str = ""  # Raw solution text from solution PDF

    @field_validator("question_text", mode="before")
    @classmethod
    def clean_question_text(cls, v: str) -> str:
        """Normalize whitespace and common encoding artifacts."""
        if not v:
            return v
        v = v.replace("\u2019", "'").replace("\u2018", "'")
        v = v.replace("\u201c", '"').replace("\u201d", '"')
        v = v.replace("\u2013", "-").replace("\u2014", "-")
        v = v.replace("\u00a0", " ")
        # Collapse multiple spaces/newlines
        import re
        v = re.sub(r"[ \t]+", " ", v)
        v = re.sub(r"\n{3,}", "\n\n", v)
        return v.strip()

    def content_hash(self) -> str:
        """Generate a stable hash from question content for deduplication."""
        content = f"{self.question_text}|{'|'.join(self.options)}"
        return hashlib.md5(content.encode()).hexdigest()[:12]


class Question(BaseModel):
    """A fully enriched question ready for PDF compilation."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    year: str = ""
    exam_type: str = ""
    section: Section = Section.UNKNOWN
    topic: str = ""
    question_number: int = 0
    direction_text: str = ""  # Passage/puzzle context
    question_text: str = ""
    options: list[str] = Field(default_factory=list)
    correct_option: str = ""
    formal_solution: str = ""
    layman_explanation: str = ""
    exam_shortcut: str = ""
    chart_image_path: str = ""
    chart_image_b64: str = ""


    @model_validator(mode="after")
    def generate_id_if_needed(self) -> "Question":
        """Auto-generate a stable ID from content if not provided."""
        if not self.id or len(self.id) < 4:
            content = f"{self.year}|{self.question_number}|{self.question_text[:100]}"
            self.id = hashlib.md5(content.encode()).hexdigest()[:8]
        return self

    def has_solution(self) -> bool:
        return bool(self.correct_option or self.formal_solution)


class QuestionBank(BaseModel):
    """Container for the full collection of enriched questions."""
    title: str = "IBPS PO Complete Archive"
    generated_at: str = ""
    total_questions: int = 0
    questions: list[Question] = Field(default_factory=list)

    @model_validator(mode="after")
    def update_count(self) -> "QuestionBank":
        self.total_questions = len(self.questions)
        return self

    def by_section(self) -> dict[Section, list[Question]]:
        """Group questions by section."""
        groups: dict[Section, list[Question]] = {}
        for q in self.questions:
            groups.setdefault(q.section, []).append(q)
        return groups

    def by_year(self) -> dict[str, list[Question]]:
        """Group questions by exam year."""
        groups: dict[str, list[Question]] = {}
        for q in self.questions:
            groups.setdefault(q.year, []).append(q)
        return groups

    def stats(self) -> dict:
        """Return summary statistics."""
        by_sec = self.by_section()
        by_yr = self.by_year()
        return {
            "total": self.total_questions,
            "by_section": {s.value: len(qs) for s, qs in by_sec.items()},
            "by_year": {y: len(qs) for y, qs in sorted(by_yr.items())},
            "with_solutions": sum(1 for q in self.questions if q.has_solution()),
        }
