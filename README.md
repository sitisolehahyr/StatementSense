# StatementSense API

StatementSense is a FastAPI service that accepts a `.zip` archive of PDF bank statements, extracts key financial metrics with a LangGraph pipeline, and returns a consolidated JSON summary. The graph workflow relies on LangChain tools/function-calling to capture structured output from the configured LLM while keeping the API resilient—individual statement failures are reported without stopping the whole request.

## Features
- FastAPI endpoint `/process` that accepts a `.zip` upload with multiple PDF statements.
- LangGraph flow that loads each PDF, invokes an LLM with tool-calling, and normalizes the response via Pydantic models.
- Pluggable LLM provider (OpenAI, Anthropic, Gemini) selected with environment variables; a deterministic mock extractor is available for local/offline work.
- Graceful error handling—problematic PDFs are marked as `failed` in the aggregated response.
- Sample statements and a ready-made ZIP archive for quick testing.
- Pytest suite covering the LangGraph pipeline and the HTTP endpoint.

## Project Structure
```
app/
  config.py        # Environment-driven settings
  graph.py         # LangGraph definition and execution helpers
  llm.py           # Provider selection + mock structured chat model
  main.py          # FastAPI application & endpoint
  models.py        # Pydantic schemas for tool calling and responses
  pdf_utils.py     # Thin wrapper around pypdf text extraction
sample_data/
  statements/      # Three sample statements (two good, one malformed)
  sample_statements.zip
tests/             # Pytest coverage for graph + API behavior
```

## LangGraph Flow
```
            ┌──────────────┐
            │  load_pdf    │
            └──────┬───────┘
                   │ (ok)
                   ▼
            ┌──────────────┐
            │  extract_*   │
            └──────┬───────┘
            (fail) │   │ (success)
                   ▼   ▼
                 [END]
```
- `load_pdf`: Reads PDF text with `pypdf`. Any exception marks the file as `failed`.
- `extract_structured_data`: Formats the text into a LangChain prompt, binds the `StatementData` Pydantic model as a tool, and invokes the configured chat model. Successful tool calls update the state with `status="processed"`; otherwise we surface a descriptive error.

## Getting Started

### 1. Clone & Install
```bash
cd StatementSense
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment
Copy the sample configuration and adjust as needed:
```bash
cp .env.example .env
```
Set `LLM_PROVIDER` to one of `mock`, `openai`, `anthropic`, or `gemini`.
- For cloud providers, also supply the corresponding API key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) and optionally `LLM_MODEL`.
- The default `mock` option uses a deterministic regex extractor—perfect for local development and running the included tests without external calls.

### 3. Run the API
```bash
uvicorn app.main:app --reload
```
The service will be available at http://127.0.0.1:8000. Use FastAPI docs at `/docs` for an interactive interface.

### 4. Try It Locally
```bash
curl -X POST http://127.0.0.1:8000/process \
     -H "Content-Type: multipart/form-data" \
     -F "file=@sample_data/sample_statements.zip"
```

### 5. Run Tests (optional bonus)
```bash
pytest
```

## Deploying / Sharing
- To make the API externally testable, run it locally and expose via `ngrok` (e.g., `ngrok http 8000`), or deploy to your preferred platform (Cloud Run, Lambda, etc.).
- Update the `.env` on the host with the correct LLM provider + credentials before going live.

## Notes & Future Enhancements
- The mock extractor is intentionally conservative; real provider accuracy will be higher because the graph relies on tool-calling semantics compatible with OpenAI/Anthropic/Gemini.
- Extend the graph with additional validation, post-processing, or OCR integration if you need robust support for scanned statements.
- A Dockerfile can be added to streamline containerized deployment (left as bonus work).
