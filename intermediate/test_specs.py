"""
Verification script: Test precise extraction on all 20+ papers and verify question-solution alignment.
"""
import fitz
import re
import json
from pathlib import Path

# Section definitions
SECTION_ENGLISH = "English Language"
SECTION_REASONING = "Reasoning Ability"
SECTION_QUANT = "Quantitative Aptitude"
SECTION_GA = "General / Banking Awareness"

# Paper configurations mapping filename -> {year, exam_type, sections: [(start_q, end_q, section_name)], sol_file or sol_page}
PAPER_SPECS = [
    # 2021 Prelims
    {
        "q_file": "Formatted-IBPS-PO-Prelims-2021-Memory-Based-Paper-Based-on-4th-December-2021-1.pdf",
        "sol_file": "Formatted-IBPS-PO-Prelims-2021-Memory-Based-Paper-Based-on-4th-December-2021-Solutions-1.pdf",
        "year": "2021 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # 2020 Prelims
    {
        "q_file": "IBPS-PO-Pre-2020-Memory-Based-Paper.pdf",
        "sol_file": "Formatted_IBPS_PO_PRE_memory_based_Solution-1_2020.pdf",
        "year": "2020 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # 2019 Prelims Mock 01
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-01.pdf",
        "sol_file": None, # inline solutions on page 31
        "sol_page_start": 31,
        "year": "2019 Prelims (Mock 01)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # 2019 Prelims Mock 02
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-02.pdf",
        "sol_file": None,
        "sol_page_start": 29,
        "year": "2019 Prelims (Mock 02)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # 2019 Prelims Mock 03
    {
        "q_file": "IBPS-PO-Pre-2019-Memory-Based-Paper-Mock-03.pdf",
        "sol_file": None,
        "sol_page_start": 30,
        "year": "2019 Prelims (Mock 03)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # 2018 Prelims
    {
        "q_file": "IBPS-PO-Prelims-2018-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 28,
        "year": "2018 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_REASONING),
            (66, 100, SECTION_QUANT),
        ],
    },
    # 2017 Prelims Mock 01
    {
        "q_file": "IBPS-PO-Pre-Memory-Based-2017-Mock-01.pdf",
        "sol_file": None,
        "sol_page_start": 31,
        "year": "2017 Prelims (Mock 01)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 70, SECTION_QUANT),
            (71, 100, SECTION_ENGLISH),
        ],
    },
    # 2023 Prelims
    {
        "q_file": "IBPS-PO-Prelims-Previous-Year-Paper-2023.pdf",
        "sol_file": None,
        "sol_page_start": 15,
        "year": "2023 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
            (31, 65, SECTION_QUANT),
            (66, 100, SECTION_REASONING),
        ],
    },
    # 2024 Prelims
    {
        "q_file": "IBPS-PO-Prelims-Memory-Based-2024-1.pdf",
        "sol_file": None,
        "sol_page_start": 22,
        "year": "2024 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # 2025 Prelims 23-Aug Shift 1
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-Based-on-23rd-August-1st-Shift-1.pdf",
        "sol_file": None,
        "sol_page_start": 21,
        "year": "2025 Prelims (23 Aug Shift 1)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # 2025 Prelims 23-Aug Shift 2
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-23-Aug-2025-2nd-shift.pdf",
        "sol_file": None,
        "sol_page_start": 24,
        "year": "2025 Prelims (23 Aug Shift 2)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # 2025 Prelims 24-Aug Shift 1
    {
        "q_file": "IBPS-PO-Pre-2025-Memory-Based-Paper-24-Aug-2025-1st-shift.pdf",
        "sol_file": None,
        "sol_page_start": 11,
        "year": "2025 Prelims (24 Aug Shift 1)",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
            (36, 65, SECTION_ENGLISH),
            (66, 100, SECTION_QUANT),
        ],
    },
    # 2020 Mains English
    {
        "q_file": "IBPS-PO-Mains-English-Language-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 19,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 35, SECTION_ENGLISH),
        ],
    },
    # 2020 Mains Quant
    {
        "q_file": "IBPS-PO-Mains-Quantitative-Aptitude-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 15,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 35, SECTION_QUANT),
        ],
    },
    # 2020 Mains Reasoning
    {
        "q_file": "IBPS-PO-Mains-Reasoning-2020-Memory-Based-Paper.pdf",
        "sol_file": None,
        "sol_page_start": 16,
        "year": "2020 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 45, SECTION_REASONING),
        ],
    },
    # 2019 Mains
    {
        "q_file": "ibps-po-mains-2019.pdf",
        "sol_file": "ibps-po-mains-2019-solutions.pdf",
        "year": "2019 Mains",
        "exam_type": "Mains",
        "sections": [
            (1, 45, SECTION_REASONING),
            (46, 80, SECTION_QUANT),
            (81, 115, SECTION_ENGLISH),
        ],
    },
    # 2016 Prelims English
    {
        "q_file": "IBPS-PO-Prelims-2016-English.pdf",
        "sol_file": "IBPS-PO-2016-English-Answers-1.pdf",
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 30, SECTION_ENGLISH),
        ],
    },
    # 2016 Prelims Quant
    {
        "q_file": "IBPS-PO-PRE-QUANTITATIVE-APPTITUDEMEMORY-BASED.pdf",
        "sol_file": "SOLUTIONS-QUANT.pdf",
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (36, 70, SECTION_QUANT),
        ],
    },
    # 2016 Prelims Reasoning
    {
        "q_file": "Reasoning-ENGLISH-1.pdf",
        "sol_file": "SOLUTIONS-REASONING.pdf",
        "year": "2016 Prelims",
        "exam_type": "Prelims",
        "sections": [
            (1, 35, SECTION_REASONING),
        ],
    },
]

print(f"Total Configured Papers: {len(PAPER_SPECS)}")
