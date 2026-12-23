# SukukLens | AI Financial Document Intelligence

A bilingual Retrieval-Augmented Generation (RAG)
application for analyzing sukuk and financial documents,
with evidence-based answers and page-level citations.

## Application Demo

![SukukLens application demo](docs/Demo.png)

Example using a publicly available Saudi Aramco sukuk document, showing evidence-based answers with page-level citations.

## Features

- PDF ingestion and text extraction
- Document chunking and indexing
- Hybrid TF-IDF retrieval
- Arabic and English financial queries
- LLM-powered question answering
- Financial field extraction
- Page-level source citations
- Evidence-based abstention

## Technology Stack

- Python
- FastAPI
- Scikit-learn
- PyPDF
- Groq API
- GPT-OSS-20B
- HTML, CSS, JavaScript

## Improvements

- Implemented query expansion for bilingual summaries.
- Increased LLM retrieval Top-K from 3 to 8 to recover
  relevant passages missed by the initial configuration.
- Added broader context retrieval for summarization requests.
- Validated page references against retrieved passages.

## Manual Evaluation

Tested the application on a publicly available Saudi
Aramco sukuk final terms document.

| Question | Result | Page |
|---|---|---|
| Annual profit rate | 4.125% | 2 |
| Scheduled dissolution date | 17 September 2030 | 2 |
| Aggregate face amount | USD 1.5 billion | 1 |

All three manual questions returned correct values.
An unsupported CEO-name query on a fictional sample
was also rejected instead of inventing an answer.

## Synthetic Retrieval Benchmark

33 template-based questions across 3 fictional PDFs.

- Word TF-IDF Hit@3: 55.56%
- Enhanced retrieval Hit@3: 100%
- Exact-match extraction: 100% on answerable questions

These are synthetic development results, not a general
measure of real-world accuracy or LLM performance.

## Limitations

- Text-based PDFs only; OCR is not supported.
- Label-based extraction can fail on complex PDF layouts.
- LLM answers require human verification.
- The real-document evaluation is limited to three questions.
- Research prototype, not financial or investment advice.

## Installation

    pip install -r requirements.txt
    pip install -r requirements-llm.txt

Configure OPENAI_API_KEY, OPENAI_BASE_URL and
OPENAI_MODEL as environment variables.

Do not commit API keys.

Run locally:

    python -m uvicorn app:app --port 8000

Open http://127.0.0.1:8000