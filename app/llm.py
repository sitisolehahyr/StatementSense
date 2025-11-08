from __future__ import annotations

import re
import uuid
from typing import Any, Dict, Optional, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from .config import get_settings
from .models import StatementData


def _clean_amount(value: str) -> Optional[float]:
    stripped = value.replace(",", "").strip()
    try:
        return float(stripped)
    except ValueError:
        return None


def _extract_with_regex(text: str) -> Optional[Dict[str, Any]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    combined = " " .join(lines)

    period_patterns = [
        r"statement\s*period[:\-\s]+([A-Za-z0-9,\/\-\s]+)",
        r"period[:\-\s]+([A-Za-z0-9,\/\-\s]+)",
        r"for\s+the\s+period\s+of\s+([A-Za-z0-9,\/\-\s]+)",
    ]
    statement_period: Optional[str] = None
    for pattern in period_patterns:
        match = re.search(pattern, combined, flags=re.IGNORECASE)
        if match:
            statement_period = match.group(1).strip()
            break

    # Fallback: capture first date range pattern like "Jan 1, 2024 - Jan 31, 2024"
    if statement_period is None:
        match = re.search(
            r"([A-Za-z]{3,9} \d{1,2}, \d{4})\s*[-to]+\s*([A-Za-z]{3,9} \d{1,2}, \d{4})",
            combined,
            flags=re.IGNORECASE,
        )
        if match:
            statement_period = f"{match.group(1)} - {match.group(2)}"

    amount_patterns = {
        "total_credits": [
            r"total\s+credits[:\s]+([$\d,\.]+)",
            r"credits\s+total[:\s]+([$\d,\.]+)",
        ],
        "total_debits": [
            r"total\s+debits[:\s]+([$\d,\.]+)",
            r"debits\s+total[:\s]+([$\d,\.]+)",
        ],
    }
    amounts: Dict[str, Optional[float]] = {"total_credits": None, "total_debits": None}
    for key, patterns in amount_patterns.items():
        for pattern in patterns:
            match = re.search(pattern, combined, flags=re.IGNORECASE)
            if match:
                candidate = _clean_amount(match.group(1))
                if candidate is not None:
                    amounts[key] = candidate
                    break

    if statement_period and amounts["total_credits"] is not None and amounts["total_debits"] is not None:
        return {
            "statement_period": statement_period,
            "total_credits": amounts["total_credits"],
            "total_debits": amounts["total_debits"],
        }

    return None


class MockStructuredChatModel(BaseChatModel):
    """Deterministic extractor that mimics an LLM tool call for local testing."""

    model_name: str = "regex-mock"

    @property
    def _llm_type(self) -> str:  # pragma: no cover - required by LangChain
        return "regex-mock"

    def _generate(
        self,
        messages: Sequence[BaseMessage],
        stop: Optional[Sequence[str]] = None,
        run_manager=None,
        **kwargs: Any,
    ) -> ChatResult:
        text = ""
        if messages:
            text = messages[-1].content or ""

        extracted = _extract_with_regex(text)
        if not extracted:
            failure_message = AIMessage(content="Unable to extract structured data with mock model.")
            return ChatResult(generations=[ChatGeneration(message=failure_message)])

        tool_call = {
            "id": f"call_{uuid.uuid4().hex[:8]}",
            "type": "tool",
            "name": StatementData.__name__,
            "args": extracted,
        }
        ai_message = AIMessage(content="", tool_calls=[tool_call])
        return ChatResult(generations=[ChatGeneration(message=ai_message)])


def get_chat_model() -> BaseChatModel:
    """Instantiate a chat model based on configuration."""

    settings = get_settings()
    provider = settings.llm_provider

    if provider == "openai":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:  # pragma: no cover - import guarded for optional dep
            raise ImportError("langchain-openai is required for the OpenAI provider") from exc
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required for the OpenAI provider")
        return ChatOpenAI(model=settings.model_name or "gpt-4o-mini", api_key=settings.openai_api_key, temperature=0)

    if provider == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:  # pragma: no cover
            raise ImportError("langchain-anthropic is required for the Anthropic provider") from exc
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for the Anthropic provider")
        return ChatAnthropic(model=settings.model_name or "claude-3-haiku-20240307", api_key=settings.anthropic_api_key, temperature=0)

    if provider in {"gemini", "google"}:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:  # pragma: no cover
            raise ImportError("langchain-google-genai is required for the Gemini provider") from exc
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required for the Gemini provider")
        return ChatGoogleGenerativeAI(model=settings.model_name or "gemini-1.5-pro", google_api_key=settings.gemini_api_key, temperature=0)

    # Default to a deterministic mock model for local/testing use.
    return MockStructuredChatModel()
