from __future__ import annotations

from typing import Literal, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, StateGraph

from .llm import get_chat_model
from .models import FileResult, StatementData
from .pdf_utils import load_pdf_text


class GraphState(TypedDict, total=False):
    file_path: str
    file_name: str
    content: str
    data: StatementData
    error: str
    status: Literal["processed", "failed", "loaded"]


prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are StatementSense, an assistant that extracts financial totals from bank statements. "
            "Only call the provided tool when you are fully confident in the numbers.",
        ),
        (
            "human",
            "Extract the statement period, total credits, and total debits from the following document.\n\n{document_text}",
        ),
    ]
)


def load_pdf(state: GraphState) -> GraphState:
    try:
        content = load_pdf_text(state["file_path"])
        return {**state, "content": content, "status": "loaded"}
    except Exception as exc:  # pragma: no cover - defensive logging
        return {**state, "error": f"Failed to read PDF: {exc}", "status": "failed"}


def extract_structured_data(state: GraphState) -> GraphState:
    if state.get("status") == "failed":
        return state

    model = get_chat_model().bind_tools([StatementData])
    try:
        messages = prompt.format_messages(document_text=state.get("content", ""))
        response = model.invoke(messages)
    except Exception as exc:  # pragma: no cover - surface LLM errors cleanly
        return {**state, "error": f"LLM extraction failed: {exc}", "status": "failed"}

    tool_calls = getattr(response, "tool_calls", None)
    if tool_calls:
        try:
            args = tool_calls[0]["args"]
            data = StatementData(**args)
            return {**state, "data": data, "status": "processed"}
        except Exception as exc:  # pragma: no cover
            return {**state, "error": f"Invalid tool response: {exc}", "status": "failed"}

    message = response.content if hasattr(response, "content") else ""
    error_msg = message or "LLM did not provide structured output."
    return {**state, "error": error_msg, "status": "failed"}


def _route_after_load(state: GraphState) -> Literal["ok", "error"]:
    return "error" if state.get("status") == "failed" else "ok"


def _route_after_extract(state: GraphState) -> Literal["ok", "error"]:
    return "ok" if state.get("status") == "processed" else "error"


graph = StateGraph(GraphState)
graph.add_node("load_pdf", load_pdf)
graph.add_node("extract", extract_structured_data)

graph.set_entry_point("load_pdf")
graph.add_conditional_edges("load_pdf", _route_after_load, {"ok": "extract", "error": END})
graph.add_conditional_edges("extract", _route_after_extract, {"ok": END, "error": END})

executor = graph.compile()


def process_statement(file_path: str, file_name: str) -> FileResult:
    initial_state: GraphState = {"file_path": file_path, "file_name": file_name}
    result_state = executor.invoke(initial_state)

    if result_state.get("status") == "processed" and result_state.get("data"):
        data = result_state["data"]
        if isinstance(data, dict):
            data = StatementData(**data)
        return FileResult(file_name=file_name, status="processed", data=data)

    return FileResult(file_name=file_name, status="failed", error=result_state.get("error", "Unknown error"))
