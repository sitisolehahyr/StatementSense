from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parents[1] / "sample_data" / "statements"


def build_zip(*pdf_names: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name in pdf_names:
            pdf_path = SAMPLES / name
            zf.write(pdf_path, arcname=pdf_path.name)
    buffer.seek(0)
    return buffer.getvalue()


def test_process_zip_endpoint():
    payload = build_zip("statement_jan.pdf", "statement_feb.pdf", "statement_bad.pdf")
    response = client.post(
        "/process",
        files={"file": ("statements.zip", payload, "application/zip")},
    )
    assert response.status_code == 200
    data = response.json()["summary"]
    assert data["total_files_processed"] == 2
    assert data["total_files_failed"] == 1
    assert abs(data["grand_total_credits"] - (10500.25 + 5250.50)) < 0.01
    assert abs(data["grand_total_debits"] - (4100.00 + 2100.10)) < 0.01
