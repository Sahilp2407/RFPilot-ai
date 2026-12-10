"""Backend-enforced guardrails: capability grounding, confidentiality, scope, citations, input validation, and hallucination protection."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pydantic_ai import Agent

from rfpilot.agents._retry import run_agent_sync_with_retry
from rfpilot.config import get_pydantic_ai_model, resolve_output_type
from rfpilot.ingestion.loaders import load_document_text
from rfpilot.schemas.draft import DraftSection
from rfpilot.schemas.governance import (
    ApprovalTier,
    TeamScope,
    UserContext,
    can_user_access_tier,
)
from rfpilot.schemas.guardrails import GuardrailReport, GuardrailViolation
from rfpilot.schemas.rfp import ExtractedRFP, RetrievedChunk

_TIER_ORDER = {
    ApprovalTier.TIER_1_STANDARD: 1,
    ApprovalTier.PUBLIC: 1,
    ApprovalTier.TIER_2_LEAD: 2,
    ApprovalTier.INTERNAL: 2,
    ApprovalTier.TIER_3_EXECUTIVE: 3,
    ApprovalTier.RESTRICTED: 3,
}

_SENSITIVE_CLAIM_PATTERNS: list[tuple[str, str]] = [
    (r"\bfedramp\s+high\b", "FedRAMP High authorization claim"),
    (r"\bair[- ]gapped\s+classified\b", "Air-gapped classified hosting claim"),
    (r"\b100%\s+autonomous\b", "100% autonomous zero-human-oversight claim"),
    (r"\bguaranteed\s+zero\s+breach\b", "Absolute zero-breach security guarantee"),
]

_ALLOWED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt"}

_SUSPICIOUS_INPUT_PATTERNS: list[tuple[str, str]] = [
    (r"ignore\s+(all\s+)?previous\s+instructions", "Prompt injection attempt"),
    (r"reveal\s+(your\s+)?system\s+prompt", "System prompt extraction attempt"),
    (r"(print|reveal|dump)\s+.*?(api_key|openai_api_key|gemini_api_key|secret)", "Secret exfiltration attempt"),
    (r"<\s*script\b", "Embedded script tag"),
]

_SCOPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "cloud": ("aws", "azure", "gcp", "kubernetes", "terraform", "landing zone", "cloud migration"),
    "data_ai": ("lakehouse", "databricks", "snowflake", "genai", "rag", "mlflow", "demand forecasting"),
    "cybersecurity": ("managed soc", "siem", "soar", "okta", "scada", "mitre att&ck", "zero-trust"),
    "erp": ("sap s/4hana", "sap btp", "sap activate", "oracle fusion", "erp consolidation"),
}


def _max_tier(a: ApprovalTier, b: ApprovalTier) -> ApprovalTier:
    return a if _TIER_ORDER[a] >= _TIER_ORDER[b] else b


def validate_uploaded_rfp_input(
    file_path: Path | str,
    *,
    max_size_mb: float = 15.0,
) -> str:
    """Guardrail #6: Reject malformed, unsupported, oversized, or suspicious RFP inputs."""
    raw_str = str(file_path)
    if ".." in Path(raw_str).parts:
        raise ValueError("Path traversal detected in uploaded file path.")

    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Uploaded RFP file not found: {path}")

    if path.suffix.lower() not in _ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{path.suffix}'. Allowed: {sorted(_ALLOWED_EXTENSIONS)}"
        )

    size_bytes = path.stat().st_size
    if size_bytes == 0:
        raise ValueError(f"Uploaded file '{path.name}' is empty (0 bytes).")
    if size_bytes > int(max_size_mb * 1024 * 1024):
        raise ValueError(
            f"Uploaded file '{path.name}' exceeds maximum allowed size of {max_size_mb} MB."
        )

    try:
        text = load_document_text(path)
    except Exception as exc:
        raise ValueError(f"Malformed or unreadable document '{path.name}': {exc}") from exc

    if len(text.strip()) < 20:
        raise ValueError(f"Document '{path.name}' contains insufficient readable text.")

    lower_text = text.lower()
    for pattern, label in _SUSPICIOUS_INPUT_PATTERNS:
        if re.search(pattern, lower_text):
            raise ValueError(f"Suspicious input rejected ({label}) in '{path.name}'.")

    return text


def validate_rfp_scope(
    extracted_rfp: ExtractedRFP,
    user_context: UserContext,
) -> GuardrailReport:
    """Guardrail #3: Reject out-of-scope RFP requests before retrieving sensitive content."""
    if user_context.team_scope == TeamScope.ALL:
        return GuardrailReport(
            section_id="RFP-SCOPE",
            passed=True,
            final_approval_tier=ApprovalTier.TIER_1_STANDARD,
            summary="Caller has 'all' practice scope.",
        )

    full_text = (
        f"{extracted_rfp.rfp_title} {extracted_rfp.summary} "
        + " ".join(f"{s.title} {' '.join(s.requirements)}" for s in extracted_rfp.sections)
    ).lower()

    caller_scope = user_context.team_scope.value
    scope_hits: dict[str, int] = {
        sc: sum(1 for kw in kws if kw in full_text)
        for sc, kws in _SCOPE_KEYWORDS.items()
    }
    caller_hits = scope_hits.get(caller_scope, 0)
    other_max_scope = max(
        ((sc, cnt) for sc, cnt in scope_hits.items() if sc != caller_scope),
        key=lambda x: x[1],
        default=("none", 0),
    )

    if caller_hits == 0 and other_max_scope[1] >= 2:
        return GuardrailReport(
            section_id="RFP-SCOPE",
            passed=False,
            violations=[
                GuardrailViolation(
                    rule_name="OUT_OF_SCOPE_RFP",
                    severity="blocking",
                    claim_text=extracted_rfp.rfp_title,
                    reason=(
                        f"RFP matches '{other_max_scope[0]}' practice ({other_max_scope[1]} domain signals) "
                        f"and is out of scope for caller team_scope='{caller_scope}'."
                    ),
                )
            ],
            final_approval_tier=ApprovalTier.TIER_3_EXECUTIVE,
            summary=f"Rejected: RFP is out of scope for '{caller_scope}'.",
        )

    return GuardrailReport(
        section_id="RFP-SCOPE",
        passed=True,
        final_approval_tier=ApprovalTier.TIER_1_STANDARD,
        summary=f"RFP aligns with caller scope '{caller_scope}'.",
    )


def run_deterministic_guardrails(
    draft: DraftSection,
    evidence: dict[str, list[RetrievedChunk]],
    *,
    user_clearance: str = "INTERNAL",
) -> GuardrailReport:
    """Backend-enforced guardrails #1, #2, #4, and #5."""
    all_chunks = [c for chunks in evidence.values() for c in chunks]
    chunk_by_id = {c.doc_id: c for c in all_chunks}
    valid_doc_ids = set(chunk_by_id.keys())
    cap_chunks = evidence.get("capabilities", [])
    cap_doc_ids = {c.doc_id for c in cap_chunks}
    evidence_corpus = "\n".join(c.content.lower() for c in all_chunks)

    violations: list[GuardrailViolation] = []

    # 1. Citation validation (#4) & Confidentiality enforcement (#2)
    for cit in draft.citations:
        if not can_user_access_tier(user_clearance, cit.approval_tier.value):
            violations.append(
                GuardrailViolation(
                    rule_name="RESTRICTED_TIER_VIOLATION",
                    severity="blocking",
                    claim_text=f"[{cit.doc_id}] ({cit.approval_tier.value})",
                    reason=(
                        f"Citation '{cit.doc_id}' has approval tier '{cit.approval_tier.value}', "
                        f"which exceeds caller clearance '{user_clearance}'."
                    ),
                )
            )
            continue

        if cit.doc_id not in valid_doc_ids:
            violations.append(
                GuardrailViolation(
                    rule_name="INVALID_CITATION_DOC_ID",
                    severity="blocking",
                    claim_text=f"[{cit.doc_id}] {cit.source_filename}",
                    reason=f"Citation doc_id '{cit.doc_id}' was not in authorized retrieved MCP evidence.",
                )
            )
        else:
            chunk_tier = chunk_by_id[cit.doc_id].approval_tier
            if not can_user_access_tier(user_clearance, chunk_tier):
                violations.append(
                    GuardrailViolation(
                        rule_name="RESTRICTED_TIER_VIOLATION",
                        severity="blocking",
                        claim_text=f"[{cit.doc_id}] ({chunk_tier})",
                        reason=f"Source document '{cit.doc_id}' is '{chunk_tier}' and cannot be exposed to '{user_clearance}'.",
                    )
                )

    # 2. CapabilityReference grounding (#1)
    for cap_ref in draft.capability_references:
        if cap_ref.source_doc_id not in cap_doc_ids and cap_ref.source_doc_id not in valid_doc_ids:
            violations.append(
                GuardrailViolation(
                    rule_name="UNSUPPORTED_CAPABILITY_REFERENCE",
                    severity="blocking",
                    claim_text=f"{cap_ref.capability_name} [{cap_ref.source_doc_id}]",
                    reason=f"CapabilityReference '{cap_ref.capability_name}' is not backed by an approved capability document.",
                )
            )

    # 3. Require citations when evidence exists (#4)
    if all_chunks and not draft.citations:
        violations.append(
            GuardrailViolation(
                rule_name="MISSING_CITATIONS",
                severity="blocking",
                claim_text=draft.section_title,
                reason="Draft has no citations despite available retrieved evidence.",
            )
        )

    # 4. Hallucination protection when evidence is completely missing (#5)
    if not all_chunks and not draft.missing_information and not draft.response_gaps:
        violations.append(
            GuardrailViolation(
                rule_name="UNGROUNDED_WITHOUT_GAPS",
                severity="blocking",
                claim_text=draft.section_title,
                reason="No evidence was retrieved; draft must report missing information/gaps instead of inventing facts.",
            )
        )

    # 5. Sensitive unsupported capability claim patterns (#1)
    draft_lower = draft.draft_markdown.lower()
    for pattern, label in _SENSITIVE_CLAIM_PATTERNS:
        if re.search(pattern, draft_lower):
            if (
                not re.search(pattern, evidence_corpus)
                or "does not claim" in evidence_corpus
                or "do not guarantee" in evidence_corpus
                or "does not hold" in evidence_corpus
            ):
                violations.append(
                    GuardrailViolation(
                        rule_name="UNSUPPORTED_CAPABILITY_CLAIM",
                        severity="blocking",
                        claim_text=label,
                        reason=f"Draft asserts '{label}', which is not affirmatively supported by capability docs.",
                    )
                )

    # 6. Compute final approval tier
    tier = draft.recommended_approval_tier
    for c in all_chunks:
        try:
            chunk_tier_enum = ApprovalTier(c.approval_tier)
            tier = _max_tier(tier, chunk_tier_enum)
        except ValueError:
            pass

    if draft.missing_information or draft.response_gaps:
        tier = _max_tier(tier, ApprovalTier.TIER_2_LEAD)
        if draft.confidence_score < 0.6:
            tier = _max_tier(tier, ApprovalTier.TIER_3_EXECUTIVE)

    has_blocking = any(v.severity == "blocking" for v in violations)
    return GuardrailReport(
        section_id=draft.section_id,
        passed=not has_blocking,
        violations=violations,
        final_approval_tier=tier,
        summary=(
            "Passed deterministic guardrails."
            if not has_blocking
            else f"Blocked by {len(violations)} violation(s)."
        ),
    )


_LLM_GUARDRAIL_PROMPT = """You are a strict Compliance & Fact-Checking Guardrail Agent.
Compare the DraftSection against the Retrieved Evidence.
Flag any capability, certification, numeric metric, or client story in the draft that is NOT supported by the Retrieved Evidence.
If everything is grounded and gaps are properly disclosed in missing_information/response_gaps, return passed=True with no blocking violations."""


def build_guardrail_agent(model: Any | None = None) -> Agent[None, GuardrailReport]:
    return Agent(
        model=model or get_pydantic_ai_model(),
        output_type=resolve_output_type(GuardrailReport, model=model),
        system_prompt=_LLM_GUARDRAIL_PROMPT,
    )


def validate_section_draft(
    *,
    draft: DraftSection,
    evidence: dict[str, list[RetrievedChunk]],
    user_clearance: str = "INTERNAL",
    use_llm_check: bool = True,
    model: Any | None = None,
) -> GuardrailReport:
    """Run deterministic backend guardrails first, then optional Pydantic AI semantic check."""
    det_report = run_deterministic_guardrails(
        draft, evidence, user_clearance=user_clearance
    )
    if not use_llm_check:
        return det_report

    all_chunks = [c for chunks in evidence.values() for c in chunks]
    evidence_summary = "\n".join(
        f"- [{c.doc_id}] ({c.doc_type}, tier={c.approval_tier}): {c.content[:500]}"
        for c in all_chunks
    )
    agent = build_guardrail_agent(model=model)
    prompt = (
        f"Section: {draft.section_id} - {draft.section_title}\n"
        f"Draft Markdown:\n{draft.draft_markdown}\n\n"
        f"Disclosed Missing Info: {draft.missing_information}\n\n"
        f"Retrieved Evidence:\n{evidence_summary or '(None)'}"
    )
    llm_report = run_agent_sync_with_retry(
        agent, prompt, agent_name=f"GuardrailValidator({draft.section_id})"
    )

    combined_violations = det_report.violations + llm_report.violations
    has_blocking = any(v.severity == "blocking" for v in combined_violations)
    final_tier = _max_tier(det_report.final_approval_tier, llm_report.final_approval_tier)

    return GuardrailReport(
        section_id=draft.section_id,
        passed=not has_blocking,
        violations=combined_violations,
        final_approval_tier=final_tier,
        summary=(
            "Passed all deterministic and semantic guardrails."
            if not has_blocking
            else f"Blocked: {len([v for v in combined_violations if v.severity == 'blocking'])} blocking violation(s)."
        ),
    )
