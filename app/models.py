from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class StatementData(BaseModel):
    """Structured data extracted from a single bank statement."""

    statement_period: str = Field(..., description="Date range covered by the statement")
    total_credits: float = Field(..., description="Total credited amount in the statement")
    total_debits: float = Field(..., description="Total debited amount in the statement")


class FileResult(BaseModel):
    """Outcome for a single PDF file."""

    file_name: str = Field(..., description="Original filename from the ZIP archive")
    status: Literal["processed", "failed"] = Field(..., description="Processing status")
    data: StatementData | None = Field(default=None, description="Extracted statement fields")
    error: str | None = Field(default=None, description="Error message when processing fails")


class Summary(BaseModel):
    """Aggregate summary over all processed PDFs."""

    grand_total_credits: float
    grand_total_debits: float
    total_files_processed: int
    total_files_failed: int
    files: list[FileResult]


class SummaryResponse(BaseModel):
    summary: Summary
