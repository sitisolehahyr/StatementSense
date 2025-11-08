from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile

from .graph import process_statement
from .models import FileResult, Summary, SummaryResponse

app = FastAPI(title="StatementSense API", version="0.1.0")


def _summarize(results: List[FileResult]) -> Summary:
    processed = [r for r in results if r.status == "processed" and r.data]
    failed = [r for r in results if r.status == "failed"]

    total_credits = sum(r.data.total_credits for r in processed if r.data)
    total_debits = sum(r.data.total_debits for r in processed if r.data)

    return Summary(
        grand_total_credits=total_credits,
        grand_total_debits=total_debits,
        total_files_processed=len(processed),
        total_files_failed=len(failed),
        files=results,
    )


@app.post("/process", response_model=SummaryResponse)
async def process_zip(file: UploadFile = File(...)) -> SummaryResponse:
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please upload a .zip file containing PDF statements.")

    temp_dir = tempfile.mkdtemp(prefix="statementsense_")
    temp_zip_path = Path(temp_dir) / "input.zip"

    try:
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        temp_zip_path.write_bytes(contents)

        try:
            shutil.unpack_archive(str(temp_zip_path), temp_dir, format="zip")
        except (shutil.ReadError, ValueError):
            raise HTTPException(status_code=400, detail="Unable to read the ZIP archive.")

        pdf_paths = sorted(Path(temp_dir).rglob("*.pdf"))
        if not pdf_paths:
            raise HTTPException(status_code=400, detail="No PDF files found inside the archive.")

        results: List[FileResult] = []
        for pdf_path in pdf_paths:
            result = process_statement(str(pdf_path), pdf_path.name)
            results.append(result)

        summary = _summarize(results)
        return SummaryResponse(summary=summary)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
