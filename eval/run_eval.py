"""Automated evaluation runner for the 5 synthetic sample RFPs."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfpilot.graph.workflow import run_rfp_workflow
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.storage.sqlite_store import SQLiteStore


def evaluate_all_samples() -> dict[str, Any]:
    """Run all 5 sample RFPs against ground-truth structural outlines."""
    gt_dir = ROOT / "eval" / "ground_truth"
    rfp_dir = ROOT / "eval" / "sample_rfps"
    sql = SQLiteStore()

    results: list[dict[str, Any]] = []
    for gt_file in sorted(gt_dir.glob("*.json")):
        gt = json.loads(gt_file.read_text(encoding="utf-8"))
        sample_path = rfp_dir / gt["sample_file"]
        run_id = f"EVAL-{uuid.uuid4().hex[:6].upper()}"

        user_ctx = UserContext(
            team_scope=TeamScope(gt.get("team_scope", "all")),
            max_confidentiality=ConfidentialityLevel(gt.get("max_confidentiality", "internal")),
        )
        state = run_rfp_workflow(
            run_id=run_id,
            file_path=sample_path,
            user_context=user_ctx,
            sqlite_store=sql,
        )

        extracted_sections = state.get("extracted_rfp", {}).get("sections", [])
        extracted_types = {s["section_type"] for s in extracted_sections}
        expected_types = set(gt.get("expected_section_types", []))
        recall = (
            len(extracted_types & expected_types) / len(expected_types)
            if expected_types
            else 1.0
        )

        drafts = state.get("drafts_by_section", {})
        guards = state.get("guardrails_by_section", {})
        all_gaps = [g for d in drafts.values() for g in d.get("missing_information", [])]
        passed_count = sum(1 for g in guards.values() if g.get("passed"))

        results.append(
            {
                "rfp_id": gt["rfp_id"],
                "sample_file": gt["sample_file"],
                "run_id": run_id,
                "expected_sections": len(expected_types),
                "extracted_sections": len(extracted_sections),
                "section_type_recall": round(recall, 3),
                "guardrail_pass_count": passed_count,
                "total_drafts": len(drafts),
                "gaps_detected": len(all_gaps),
                "expect_gaps": gt.get("expect_gaps", False),
            }
        )

    avg_recall = sum(r["section_type_recall"] for r in results) / len(results) if results else 0.0
    return {"average_section_recall": round(avg_recall, 3), "samples": results}


if __name__ == "__main__":
    report = evaluate_all_samples()
    print(json.dumps(report, indent=2))
