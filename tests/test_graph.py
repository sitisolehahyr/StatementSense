from __future__ import annotations

from pathlib import Path

from app.graph import process_statement

SAMPLES = Path(__file__).resolve().parents[1] / "sample_data" / "statements"


def test_process_statement_success():
    pdf_path = SAMPLES / "statement_jan.pdf"
    result = process_statement(str(pdf_path), pdf_path.name)
    assert result.status == "processed"
    assert result.data is not None
    assert abs(result.data.total_credits - 10500.25) < 0.01
    assert abs(result.data.total_debits - 4100.00) < 0.01


def test_process_statement_failure():
    pdf_path = SAMPLES / "statement_bad.pdf"
    result = process_statement(str(pdf_path), pdf_path.name)
    assert result.status == "failed"
    assert result.error is not None
