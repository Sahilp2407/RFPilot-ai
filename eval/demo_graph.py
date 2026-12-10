"""Visualize the LangGraph StateGraph and demonstrate a complete 7-node execution path."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from langgraph.checkpoint.memory import MemorySaver
from pydantic_ai.models.test import TestModel

from rfpilot.graph.workflow import (
    get_workflow_mermaid,
    resume_rfp_review,
    run_rfp_workflow,
)
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.storage.sqlite_store import SQLiteStore


def main() -> None:
    print("=== 1. LangGraph Live Mermaid Visualization ===")
    print(get_workflow_mermaid())

    print("\n=== 2. Executing 7-Node LangGraph Workflow (with Real stdio MCP) ===")
    sample_rfp = ROOT / "eval" / "sample_rfps" / "rfp_01_cloud_banking.docx"
    with tempfile.TemporaryDirectory() as tmp:
        sql = SQLiteStore(db_path=Path(tmp) / "demo.db")
        cp = MemorySaver()
        run_id = f"DEMO-{uuid.uuid4().hex[:6].upper()}"

        # Uses TestModel for deterministic offline demonstration while executing real
        # LangGraph nodes, real DOCX parsing, and real stdio MCP -> ChromaDB RAG!
        paused_state = run_rfp_workflow(
            run_id=run_id,
            file_path=sample_rfp,
            user_context=UserContext(
                team_scope=TeamScope.CLOUD,
                max_confidentiality=ConfidentialityLevel.INTERNAL,
            ),
            sqlite_store=sql,
            model=TestModel(),
            use_llm_guardrail=False,
            checkpointer=cp,
        )
        print("Paused at sales_review interrupt!")
        print("Execution trace so far:", " -> ".join(paused_state.get("execution_trace", [])))

        drafts = sql.get_section_drafts(run_id)
        decisions = {
            d["section_id"]: {
                "decision": "approved",
                "comment": "Approved in demo",
                "reviewer_id": "demo_sales_lead",
            }
            for d in drafts
        }
        final_state = resume_rfp_review(
            run_id=run_id,
            decisions=decisions,
            sqlite_store=sql,
            model=TestModel(),
            use_llm_guardrail=False,
            checkpointer=cp,
        )
        print("Resumed & completed! Final status:", final_state.get("final_status"))
        print("Full execution trace:", " -> ".join(final_state.get("execution_trace", [])))


if __name__ == "__main__":
    main()
