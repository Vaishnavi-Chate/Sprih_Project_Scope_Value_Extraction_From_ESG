# Project Implementation Documentation
 
## 1. Project purpose
 
This project is an end-to-end application for extracting greenhouse gas emission values from ESG and sustainability report PDFs.
 
The main values extracted are:
 
- Scope 1 emissions
- Scope 2 emissions
- Scope 3 emissions
 
The user uploads a PDF from the browser. The backend reads the PDF, finds useful text chunks, sends those chunks to Gemini, extracts structured values, stores the result, and shows the output in the UI.
 
If a value cannot be found safely, the app returns `NA`.
 
## 2. Main problem the project solves
 
ESG reports are long and messy. The emission values can appear in tables, charts, paragraphs, or appendix sections. A normal keyword search is not enough because different companies write the same information in different ways.
 
This project solves that by using a RAG pipeline.
 
RAG means Retrieval Augmented Generation.
 
In simple words:
 
1. Extract text from the PDF.
2. Split the text into smaller chunks.
3. Convert chunks into embeddings.
4. Store the chunks in a vector database.
5. Retrieve chunks that are most related to emission values.
6. Ask Gemini to extract structured Scope 1, Scope 2, and Scope 3 values from those chunks.
7. Use heuristic recovery when Gemini misses an explicit value.
8. Save the final result and trace details.
 
## 3. Technology stack
 
Backend:
 
- FastAPI
- Python
- SQLAlchemy
 
Frontend:
 
- HTML
- CSS
- JavaScript
 
Database:
 
- MariaDB
 
Vector database:
 
- Qdrant
 
PDF processing:
 
- PyMuPDF for normal PDF text extraction
- Tesseract OCR through pytesseract for scanned or low-text pages
 
Embeddings:
 
- FastEmbed
- Default model: `BAAI/bge-small-en-v1.5`
 
LLM:
 
- Gemini 2.5 Flash through the Gemini API
 
Tracing:
 
- OpenTelemetry
- Jaeger
- Trace records also saved in MariaDB
 
Container setup:
 
- Dockerfile
- docker-compose.yml
 
## 4. Important folders
 
`app/api`
 
This folder contains FastAPI route files. These files define the backend API endpoints used by the frontend.
 
`app/core`
 
This folder contains application configuration and experiment definitions.
 
`app/db`
 
This folder contains database models, database session setup, and startup seeding logic.
 
`app/frontend`
 
This folder contains the browser UI. It includes HTML, CSS, and JavaScript.
 
`app/schemas`
 
This folder contains Pydantic response models used by the API.
 
`app/services`
 
This is the most important backend folder. It contains the main business logic for PDF processing, chunking, embeddings, vector search, LLM extraction, tracing, storage, and evaluation.
 
`evaluation`
 
This folder contains ground truth labels, sample metrics, and the trend report.
 
`ESG_Reports`
 
This folder contains the provided ESG report PDFs used for experiments and evaluation.
 
`docs`
 
This folder contains project documentation.
 
`scripts`
 
This folder contains helper scripts for running experiments and exporting reports.
 
## 5. How the app starts
 
The main application starts from:
 
```text
app/main.py
```
 
When the FastAPI app starts, it performs startup work inside the lifespan function.
 
The startup steps are:
 
1. Configure tracing.
2. Initialize the database.
3. Create database tables if they do not exist.
4. Seed experiment configs.
5. Seed ground truth labels from `evaluation/ground_truth.json`.
6. Connect to Qdrant.
7. Create the Qdrant collection if needed.
8. Serve the frontend files.
 
The browser page is served from:
 
```text
app/frontend/index.html
```
 
The static frontend files are mounted under:
 
```text
/static
```
 
## 6. Docker services
 
The project uses Docker Compose to run all required services together.
 
The services are:
 
`app`
 
Runs the FastAPI backend and serves the frontend.
 
`mariadb`
 
Stores document records, extraction results, traces, ground truth, experiments, and evaluation runs.
 
`qdrant`
 
Stores text chunk embeddings and allows similarity search.
 
`jaeger`
 
Shows tracing information for debugging.
 
The service setup is defined in:
 
```text
docker-compose.yml
```
 
## 7. Environment configuration
 
The app reads settings from:
 
```text
.env
```
 
The template file is:
 
```text
.env.example
```
 
Important values include:
 
```text
DATABASE_URL
QDRANT_URL
EMBEDDING_PROVIDER
FASTEMBED_MODEL
LLM_PROVIDER
GEMINI_API_KEY
GEMINI_MODEL
DEFAULT_EXPERIMENT
```
 
The default LLM provider is Gemini:
 
```text
LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-2.5-flash
```
 
The user must add a valid Gemini API key:
 
```text
GEMINI_API_KEY=your_api_key_here
```
 
## 8. Frontend implementation
 
The frontend is simple and direct.
 
Files:
 
```text
app/frontend/index.html
app/frontend/styles.css
app/frontend/app.js
```
 
The frontend lets the user:
 
- View processed PDFs.
- Upload a new PDF.
- Select an experiment.
- Run evaluation.
- View trace JSON for each processed PDF.
 
When the page loads, JavaScript calls backend APIs to fetch:
 
- Existing document rows
- Evaluation trend data
- Experiment options
 
When the user uploads a PDF, the frontend sends the file to:
 
```text
POST /api/documents/upload
```
 
The frontend then waits for the backend response and refreshes the table.
 
## 9. Upload API implementation
 
The upload route is implemented in:
 
```text
app/api/documents.py
```
 
The endpoint is:
 
```text
POST /api/documents/upload?experiment=prompt_v3
```
 
The route checks:
 
1. The uploaded file has a filename.
2. The file ends with `.pdf`.
3. The file is not empty.
 
After validation, it calls:
 
```text
ExtractionService.process_upload()
```
 
The main orchestration happens in:
 
```text
app/services/extraction.py
```
 
## 10. Main extraction service
 
The central pipeline class is:
 
```text
ExtractionService
```
 
It is implemented in:
 
```text
app/services/extraction.py
```
 
This service controls the full PDF processing flow.
 
Its main responsibilities are:
 
1. Save the uploaded PDF.
2. Create a document record in MariaDB.
3. Create an extraction record with status `processing`.
4. Extract text from the PDF.
5. Split text into chunks.
6. Store chunk embeddings in Qdrant.
7. Retrieve the most relevant chunks.
8. Send retrieved chunks to the LLM extraction layer.
9. Save extracted Scope values in MariaDB.
10. Save trace details.
11. Return the response to the frontend.
 
This service is the glue that connects all other parts.
 
## 11. PDF storage step
 
Uploaded PDFs are saved by:
 
```text
app/services/storage.py
```
 
The file is stored under:
 
```text
storage/raw
```
 
The storage service also computes a content hash. This helps identify the file content.
 
After saving the PDF, the app creates a `documents` row in MariaDB.
 
The document row stores:
 
- Filename
- Storage path
- Content hash
- Page count
- Text character count
- Extraction method
- Created time
 
## 12. PDF text extraction step
 
PDF text extraction is implemented in:
 
```text
app/services/pdf_extractor.py
```
 
The app first tries normal text extraction using PyMuPDF.
 
Normal extraction works well when the PDF contains selectable text.
 
Some PDFs are scanned images. In those cases, normal extraction may return very little text.
 
For low-text pages, the app can use OCR.
 
OCR means Optical Character Recognition. It reads text from images.
 
The OCR fallback uses:
 
```text
pytesseract
```
 
The extractor returns page-level text. Each page has:
 
- Page number
- Extracted text
- Extraction method
 
This page-level structure is important because chunk metadata can later show which pages were used.
 
## 13. Text chunking step
 
Chunking is implemented in:
 
```text
app/services/chunker.py
```
 
Large PDF text is too long to send as one piece. The project splits it into smaller chunks.
 
Each chunk stores:
 
- Chunk index
- Text
- Start page
- End page
 
The chunk size and overlap come from the selected experiment.
 
For example:
 
```text
prompt_v1 uses smaller chunks
prompt_v2 uses larger chunks
prompt_v3 uses the largest and most careful retrieval setup
```
 
Overlap is used so that important text is not lost when a sentence or table row falls near a chunk boundary.
 
## 14. Embedding step
 
Embeddings are created in:
 
```text
app/services/embeddings.py
```
 
An embedding is a list of numbers that represents the meaning of text.
 
The project uses FastEmbed locally. This means the embedding model runs inside the app environment instead of calling a remote API.
 
Default model:
 
```text
BAAI/bge-small-en-v1.5
```
 
This model creates 384-dimensional vectors.
 
The app creates embeddings for every text chunk.
 
Later, it also creates an embedding for the search query.
 
The query embedding is compared with chunk embeddings in Qdrant.
 
## 15. Vector database step
 
Qdrant logic is implemented in:
 
```text
app/services/vector_store.py
```
 
The vector store does three main things:
 
1. Ensure the Qdrant collection exists.
2. Upsert chunks and their embeddings.
3. Retrieve chunks relevant to the extraction query.
 
Each stored Qdrant point contains:
 
- Vector embedding
- Document id
- Filename
- Chunk index
- Page start
- Page end
- Original chunk text
 
When the app retrieves chunks, it filters by document id. This ensures that the app searches only inside the current PDF, not across all PDFs.
 
The retrieved chunks are returned with:
 
- Text
- Similarity score
- Page range
- Chunk index
 
## 16. Retrieval query
 
The retrieval query is defined in:
 
```text
app/core/experiments.py
```
 
The query contains words related to greenhouse gas emissions, Scope 1, Scope 2, Scope 3, total emissions, tCO2e, and market-based values.
 
The purpose of the query is to find chunks that are likely to contain emission tables or emission summaries.
 
The number of chunks retrieved depends on the experiment.
 
Examples:
 
```text
prompt_v1 retrieves top 5 chunks
prompt_v2 retrieves top 8 chunks
prompt_v3 retrieves top 10 chunks
```
 
## 17. Prompt creation
 
Prompt creation is implemented in:
 
```text
app/services/llm.py
```
 
The function is:
 
```text
build_prompt()
```
 
The prompt contains:
 
- Task description
- Experiment instructions
- Required JSON shape
- Safety rules
- Retrieved chunk text
 
The prompt tells Gemini to return only JSON.
 
The required output shape is:
 
```json
{
  "scope_1": {
    "value": "number or null",
    "unit": "unit or null",
    "raw_text": "evidence or null",
    "confidence": 0.0
  },
  "scope_2": {
    "value": "number or null",
    "unit": "unit or null",
    "raw_text": "evidence or null",
    "confidence": 0.0
  },
  "scope_3": {
    "value": "number or null",
    "unit": "unit or null",
    "raw_text": "evidence or null",
    "confidence": 0.0
  }
}
```
 
The prompt also tells the model not to use:
 
- Goals
- Targets
- Percentages
- Avoided emissions
- Intensity metrics
- Combined Scope 1 plus Scope 2 values as individual values
 
## 18. Gemini API call
 
Gemini API logic is implemented in:
 
```text
GeminiRunner
```
 
This class is in:
 
```text
app/services/llm.py
```
 
The app sends a POST request to:
 
```text
models/gemini-2.5-flash:generateContent
```
 
The request includes:
 
- System instruction
- User prompt
- Temperature
- Top p
- Max output tokens
- JSON response MIME type
 
The model response is parsed as JSON.
 
The code also extracts token usage when Gemini returns usage metadata.
 
The project now saves Gemini audit details in the trace output under:
 
```text
_llm_audit
```
 
That audit block includes:
 
- Request URL
- Request body
- Response text
- Raw response JSON
- Parsed JSON
- Parsed LLM payload
- Heuristic recovery result
- Whether recovery was applied
- Final output
 
This makes debugging much easier.
 
## 19. Parsing Gemini output
 
Gemini should return JSON, but models may vary key names.
 
The parser accepts common forms such as:
 
```text
scope_1
Scope 1
scope1
Scope 1 Emissions
scope_1_emissions
```
 
It also supports nested output under:
 
```text
scopes
```
 
This prevents valid Gemini responses from being converted to `NA` just because the key names are slightly different.
 
The parser converts empty values such as `NA`, `N/A`, `null`, and `none` into Python `None`.
 
The frontend displays Python `None` as:
 
```text
NA
```
 
## 20. Heuristic extraction and recovery
 
The heuristic extractor is implemented in:
 
```text
app/services/llm.py
```
 
The function is:
 
```text
heuristic_extract()
```
 
It scans the retrieved chunk text for labels like:
 
```text
Scope 1
Total Scope 1
Scope 2
Scope 3
Total Scope 3 emissions
```
 
After it finds a label, it searches nearby text for a number and a CO2e unit.
 
Examples of accepted units include:
 
```text
tCO2e
MT CO2e
tonnes CO2e
metric tons CO2e
Mt-CO2e
```
 
The heuristic also avoids unsafe matches.
 
It skips:
 
- Years such as 2024 or 2030
- The numbers 1, 2, and 3 when they are just scope labels
- Percentages
- Target or reduction language
- Combined Scope 1 plus Scope 2 totals
 
The heuristic is used in two ways.
 
First, it can be used as a local fallback extractor when `LLM_PROVIDER=heuristic`.
 
Second, when Gemini is used, the heuristic still runs over the retrieved chunks. If Gemini returns null for a scope but the heuristic finds an explicit value in the chunks, the project fills that missing value.
 
This recovery step helps when Gemini is too conservative and returns `NA` even though the chunk clearly contains the number.
 
## 21. Final payload
 
The final extraction payload contains:
 
- Scope 1 value
- Scope 1 unit
- Scope 1 raw evidence text
- Scope 1 confidence
- Scope 2 value
- Scope 2 unit
- Scope 2 raw evidence text
- Scope 2 confidence
- Scope 3 value
- Scope 3 unit
- Scope 3 raw evidence text
- Scope 3 confidence
 
The payload is saved in the `extractions` table.
 
The API response also includes a display dictionary. This is what the frontend table uses.
 
If a value is missing, the display output is:
 
```text
NA
```
 
## 22. Database tables
 
The database models are implemented in:
 
```text
app/db/models.py
```
 
Important tables:
 
`documents`
 
Stores PDF-level information.
 
`extractions`
 
Stores extracted Scope 1, Scope 2, and Scope 3 values.
 
`traces`
 
Stores debugging information for each extraction run.
 
`experiments`
 
Stores experiment configuration.
 
`ground_truth`
 
Stores expected values used for evaluation.
 
`evaluation_runs`
 
Stores evaluation metrics and per-document results.
 
## 23. Trace implementation
 
Tracing is implemented in:
 
```text
app/services/tracing.py
app/api/traces.py
```
 
Each upload creates a trace record.
 
The trace contains:
 
- Document id
- Extraction id
- Experiment name
- Status
- Model name
- Prompt
- Retrieved chunks
- Token input count
- Token output count
- Latency
- Cost estimate
- Final output
- Error message if any
 
For Gemini runs, the final output also contains:
 
```text
_llm_audit
```
 
This helps answer important debugging questions:
 
- Did the correct chunks reach the prompt?
- Did the prompt reach Gemini?
- Did Gemini return values or null?
- Did parsing lose the values?
- Did heuristic recovery fill missing values?
 
## 24. Experiments
 
Experiments are defined in:
 
```text
app/core/experiments.py
```
 
There are three experiments.
 
`prompt_v1`
 
This is the baseline. It uses smaller chunks and a simple extraction prompt.
 
`prompt_v2`
 
This version uses larger chunks and better instructions for current-year table extraction.
 
`prompt_v3`
 
This is the default and most careful version. It uses larger retrieval, stricter NA behavior, and rules to avoid targets, percentages, avoided emissions, and aggregate Scope 1 plus Scope 2 values.
 
Experiments let the project compare different retrieval and prompt strategies.
 
## 25. Evaluation implementation
 
Evaluation logic is implemented in:
 
```text
app/services/evaluation.py
```
 
Ground truth labels are stored in:
 
```text
evaluation/ground_truth.json
```
 
Each ground truth record contains:
 
- Filename
- Scope 1 expected value and unit
- Scope 2 expected value and unit
- Scope 3 expected value and unit
- Source note
 
Evaluation is filename-based.
 
This means a PDF affects metrics only if its filename exists in the ground truth file.
 
If the user uploads a new PDF that is not in ground truth, it will show in the frontend document table, but it will not affect evaluation metrics.
 
For each filename and experiment, the evaluator uses the latest extraction.
 
## 26. Evaluation metrics
 
The UI shows important metrics.
 
`Availability F1`
 
This measures whether the system correctly decides value versus NA.
 
It answers:
 
```text
Did the app know that a scope value exists or does not exist?
```
 
It does not check whether the exact number is correct.
 
`Numeric Accuracy`
 
This checks whether the predicted number is within 5 percent of the ground truth number.
 
For example:
 
```text
Expected: 100000
Predicted: 103000
Relative error: 3 percent
Result: correct
```
 
`Hallucination Rate`
 
This measures how often the app predicts a number when the correct answer is NA.
 
Lower is better.
 
`Miss Rate`
 
This measures how often the app returns NA when the correct answer has a value.
 
Lower is better.
 
`Exact-or-numeric match`
 
This is the main combined score.
 
It checks:
 
- Value versus NA decision
- Numeric match within 5 percent
- Unit match
 
Higher is better.
 
## 27. How results change with more PDFs
 
Evaluation uses all PDFs listed in ground truth.
 
If ground truth has 10 PDFs, each with 3 scope fields, there are 30 fields.
 
If only 1 PDF has been processed, the other 9 PDFs are treated as missing predictions.
 
This can make scores look low.
 
As more ground truth PDFs are processed:
 
- Availability recall usually improves.
- Miss rate usually goes down.
- Numeric accuracy improves if extracted numbers are correct.
- Exact-or-numeric match improves if values, numbers, and units are correct.
- Hallucination rate may increase if the app predicts values for scopes that should be NA.
 
For a fair evaluation, process all PDFs in `ESG_Reports` for the selected experiment before running evaluation.
 
## 28. Important API endpoints
 
Document APIs:
 
```text
GET /api/documents
POST /api/documents/upload
GET /api/documents/{document_id}
```
 
Trace APIs:
 
```text
GET /api/traces
GET /api/traces/{trace_id}
```
 
Evaluation APIs:
 
```text
POST /api/evaluations/run
POST /api/evaluations/run-all
GET /api/evaluations
GET /api/evaluations/trend
GET /api/evaluations/ground-truth
GET /api/evaluations/experiments
```
 
Health API:
 
```text
GET /api/health
```
 
## 29. How to run the project
 
From Windows PowerShell:
 
```powershell
Copy-Item .env.example .env
```
 
Then edit `.env` and add:
 
```text
GEMINI_API_KEY=your_api_key_here
```
 
Start the project:
 
```powershell
docker compose up --build
```
 
Open the frontend:
 
```text
http://localhost:8000
```
 
Open API docs:
 
```text
http://localhost:8000/docs
```
 
Open Jaeger:
 
```text
http://localhost:16686
```
 
Open Qdrant dashboard:
 
```text
http://localhost:6333/dashboard
```
 
## 30. How to run experiments
 
Run one experiment:
 
```powershell
docker compose exec app python scripts/run_experiment.py --experiment prompt_v3
```
 
Run all experiments:
 
```powershell
docker compose exec app python scripts/run_all_experiments.py
```
 
Export trend report:
 
```powershell
docker compose exec app python scripts/export_trend_report.py
```
 
## 31. How to debug wrong extraction
 
If a PDF gives wrong values, use the trace.
 
Steps:
 
1. Open the frontend.
2. Find the PDF row.
3. Click `View` in the Trace column.
4. Check `retrieved_chunks`.
5. Check `prompt`.
6. Check `final_output`.
7. Check `final_output._llm_audit`.
 
Important things to check:
 
- Are the correct emission table chunks retrieved?
- Does the prompt include those chunks?
- Did Gemini return null or a value?
- Did the parser understand Gemini output?
- Did heuristic recovery find an explicit value?
 
If the retrieved chunks do not contain the correct text, the issue is likely retrieval.
 
If the chunks contain the value but Gemini returns null, the issue is likely model conservativeness.
 
If Gemini returns a value but final output is NA, the issue is likely parsing.
 
If recovery finds a value, the pipeline can still fill the missing output.
 
## 32. Why the app can still make mistakes
 
PDF extraction is difficult.
 
Common problems:
 
- Tables can be split across lines.
- Chart labels can lose their visual layout.
- Some reports show many years.
- Some reports show Scope 1 plus Scope 2 combined.
- Some values are targets, not actual emissions.
- Some values are intensity metrics, not total emissions.
- OCR can misread text.
- Units can be written in many different ways.
 
The project is designed to be traceable so that each mistake can be inspected.
 
## 33. Main implementation decisions
 
The project uses FastAPI because it is simple and well suited for API-based applications.
 
The project uses MariaDB because structured records such as documents, extractions, traces, and evaluations fit well in relational tables.
 
The project uses Qdrant because vector search is useful for finding relevant chunks inside long PDFs.
 
The project uses FastEmbed locally because it avoids a separate embedding API call and keeps embedding cost low.
 
The project uses Gemini 2.5 Flash because it can read retrieved chunks and return structured JSON.
 
The project uses heuristic recovery because LLMs can be too conservative or inconsistent. The heuristic gives a deterministic backup for explicit values in the retrieved text.
 
The project uses traces because extraction quality depends on many steps. Without traces, it is hard to know whether an error came from text extraction, retrieval, prompt construction, LLM response, parsing, or storage.
 
## 34. Simple mental model
 
Think of the project like this:
 
```text
PDF upload
Text extraction
Chunking
Embeddings
Vector search
Gemini extraction
Heuristic recovery
Database save
Trace save
Frontend display
Evaluation
```
 
Each step has one clear job.
 
The most important idea is that embeddings do not extract the final values. Embeddings only help find the right text chunks.
 
The final values are extracted by Gemini and checked by the heuristic recovery logic.
 
## 35. Summary
 
This project is a complete RAG-based extraction system.
 
It accepts ESG PDFs, extracts text, retrieves relevant chunks, uses Gemini to extract Scope 1, Scope 2, and Scope 3 emissions, applies heuristic recovery for missed explicit values, stores all results, records traces, and evaluates performance against ground truth.
 
The implementation focuses on being understandable, reproducible, debuggable, and measurable.
 
 
 