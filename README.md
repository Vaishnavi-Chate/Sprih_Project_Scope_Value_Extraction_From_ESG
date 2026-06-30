# Emission Data Extraction: End-to-End RAG Pipeline

This repo implements the assignment in `assignment_backend_AI.pdf`: upload ESG/sustainability PDFs, extract Scope 1, Scope 2, and Scope 3 emission totals, show results in a frontend table, persist records, trace every run, and evaluate multiple RAG experiments.

For a beginner-friendly explanation of every concept and every part of the project, read:

```text
docs/PROJECT_DOCUMENTATION.md
```

## Quick start

1. Copy the environment file:

   ```bash
   cp .env.example .env
   ```

2. Start the full stack:

   ```bash
   docker compose up
   ```

Open the app at `http://localhost:8000`.

The first document extraction downloads only the small FastEmbed embedding model into `model_cache/`. Gemini 2.5 Flash is called through the API, so the app no longer downloads local LLM weights.

Useful service URLs:

- App and API: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Jaeger traces: `http://localhost:16686`
- Qdrant: `http://localhost:6333/dashboard`

The app creates database tables and seeds experiment configs plus `evaluation/ground_truth.json` automatically on startup. No manual migrations or DB setup are required.

## Stack

- Backend: FastAPI
- Frontend: static HTML/CSS/JS served by FastAPI
- Database: MariaDB
- Vector store: Qdrant
- Object storage: local mounted blob storage under `storage/raw`
- Tracing: Jaeger/OpenTelemetry plus detailed trace records persisted in MariaDB
- OCR: Tesseract via `pytesseract`
- Embeddings: local FastEmbed (`BAAI/bge-small-en-v1.5`) by default
- LLM extraction: Gemini 2.5 Flash through the Gemini API by default

The default low-RAM path uses a Gemini API key for extraction and keeps embeddings local:

```env
EMBEDDING_PROVIDER=fastembed
FASTEMBED_MODEL=BAAI/bge-small-en-v1.5
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

FastEmbed's default model uses 384-dimensional vectors. If you previously ran the project with another embedding dimension, clear the old Qdrant volume or use a new collection name before re-uploading PDFs:

```bash
docker compose down -v
```

Then restart:

```bash
docker compose up --build
```
## Architecture

```text
Frontend table
  -> FastAPI upload endpoint
  -> local blob storage
  -> PyMuPDF text extraction
  -> Tesseract OCR fallback for low-text pages
  -> chunking by experiment config
  -> embeddings
  -> Qdrant upsert and retrieval
  -> prompt construction
  -> Gemini Flash extraction
  -> MariaDB documents/extractions/traces/evaluations
  -> Jaeger span export
```

Important modules:

- `app/api/`: FastAPI routes
- `app/db/`: SQLAlchemy models, session, startup seeding
- `app/services/pdf_extractor.py`: embedded text extraction and OCR fallback
- `app/services/chunker.py`: chunking strategy
- `app/services/embeddings.py`: local FastEmbed embeddings
- `app/services/vector_store.py`: Qdrant collection, upsert, retrieval
- `app/services/llm.py`: prompt building, Gemini extraction, heuristic fallback
- `app/services/extraction.py`: end-to-end orchestration
- `app/services/evaluation.py`: metric computation and trend persistence
- `evaluation/`: labels, sample metrics, trend report
- `scripts/`: bulk experiment/evaluation helpers

## API

- `GET /api/documents`: table rows
- `POST /api/documents/upload?experiment=prompt_v3`: upload and process one PDF
- `GET /api/traces/{trace_id}`: full trace payload with prompt, retrieved chunks, model, tokens, latency, cost, final output
- `POST /api/evaluations/run?experiment=prompt_v3`: compute metrics for the latest predictions against labels
- `GET /api/evaluations/trend`: trend data for the frontend
- `GET /api/evaluations/experiments`: experiment configs

## Experiments

Three experiment configurations live in `app/core/experiments.py`:

- `prompt_v1`: baseline prompt, smaller chunks, top-5 retrieval
- `prompt_v2`: larger chunks, top-8 retrieval, current-year/table instructions
- `prompt_v3`: strict NA guardrails, top-10 retrieval, unit normalization, Scope 2 market-based preference

Run all provided PDFs for an experiment inside the app container:

```bash
docker compose exec app python scripts/run_experiment.py --experiment prompt_v1
docker compose exec app python scripts/run_experiment.py --experiment prompt_v2
docker compose exec app python scripts/run_experiment.py --experiment prompt_v3
```

Or run all three experiments and evaluations in one command:

```bash
docker compose exec app python scripts/run_all_experiments.py
```

Export a fresh Markdown trend table:

```bash
docker compose exec app python scripts/export_trend_report.py
```

The written experiment analysis is in `evaluation/trend_report.md`.

## Evaluation design

Ground truth is stored in `evaluation/ground_truth.json`. Each scope has a reviewed value/unit pair or `null` when the correct output is `NA`. This makes missing Scope 3, aggregate-only Scope 1+2 rows, reduction targets, and intensity metrics measurable edge cases.

Metrics:

- Availability accuracy/F1: value vs `NA` decision quality
- Numeric accuracy at 5 percent tolerance: resilient to comma formatting and minor unit text variation
- Unit accuracy: detects unit drift
- Hallucination rate: predicted a value when label says `NA`
- Miss rate: returned `NA` when label has a value
- Exact-or-numeric match: combined main score

## Notes for reviewers

- The raw assignment PDF and provided ESG reports are included.
- Uploaded PDFs are stored under `storage/raw`.
- Trace details are persisted even if Jaeger is unavailable.
- If a PDF fails to process, the frontend returns `NA` fields and the trace/error record remains debuggable.
- Some labels are intentionally partial. The label file documents where values came from and where chart/manual review is still needed.
