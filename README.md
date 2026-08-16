# 🏦 IBPS PO Complete Question Bank & Archive

A comprehensive study archive and automated processing pipeline for IBPS PO exam papers (2016–2025).

## ✨ Features
- **1,500+ Curated Questions** across Quantitative Aptitude, Reasoning Ability, English Language, and General Awareness.
- **100% Solutions Coverage**: Formal step-by-step solutions, layman explanations, and 30-second exam shortcuts.
- **Standalone Interactive Study Guide**: Responsive HTML with print-to-PDF support, topic badges, and color-coded sections.
- **Vercel Ready**: Pre-configured for one-click static hosting.

## 🚀 Live Preview
Hosted on Vercel at your custom domain or Vercel URL.

## 🛠️ Pipeline Architecture
- `extractor.py`: Extracts and parses raw questions and direction passages from PDFs.
- `enricher.py`: LLM-assisted enrichment engine with SQLite caching.
- `generate_explanations.py`: Solves and generates explanations and shortcuts.
- `compiler.py`: Renders the question bank into standalone HTML via Jinja2.
- `main.py`: CLI orchestration tool.

## 📦 Deployment to Vercel
```bash
npx vercel --prod
```
