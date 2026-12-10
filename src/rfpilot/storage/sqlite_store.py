"""SQLite persistence for document metadata, RFP runs, drafts, reviews, and audit logs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from rfpilot.config import get_settings
from rfpilot.schemas.governance import AuditLogEntry


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteStore:
    """Thread-safe SQLite store for RFPilot metadata and immutable audit logs."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else get_settings().db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    industry TEXT NOT NULL DEFAULT 'cross_industry',
                    technologies_json TEXT NOT NULL DEFAULT '[]',
                    team_scope TEXT NOT NULL DEFAULT 'all',
                    confidentiality_level TEXT NOT NULL DEFAULT 'INTERNAL',
                    outcome TEXT NOT NULL DEFAULT 'na',
                    approval_tier TEXT NOT NULL DEFAULT 'INTERNAL',
                    allowed_sections_json TEXT NOT NULL DEFAULT '[]',
                    source_file TEXT NOT NULL DEFAULT '',
                    content_hash TEXT NOT NULL DEFAULT '',
                    is_synthetic INTEGER NOT NULL DEFAULT 1,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rfp_runs (
                    run_id TEXT PRIMARY KEY,
                    rfp_filename TEXT NOT NULL,
                    client_name TEXT NOT NULL DEFAULT '',
                    rfp_title TEXT NOT NULL DEFAULT '',
                    user_team_scope TEXT NOT NULL DEFAULT 'all',
                    user_clearance TEXT NOT NULL DEFAULT 'confidential',
                    status TEXT NOT NULL DEFAULT 'running',
                    overall_approval_tier TEXT NOT NULL DEFAULT 'tier_2_lead',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS section_drafts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    section_id TEXT NOT NULL,
                    section_title TEXT NOT NULL,
                    section_type TEXT NOT NULL,
                    draft_markdown TEXT NOT NULL,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    gaps_json TEXT NOT NULL DEFAULT '[]',
                    confidence_score REAL NOT NULL DEFAULT 0.0,
                    approval_tier TEXT NOT NULL DEFAULT 'tier_2_lead',
                    guardrail_passed INTEGER NOT NULL DEFAULT 0,
                    guardrail_notes_json TEXT NOT NULL DEFAULT '[]',
                    review_status TEXT NOT NULL DEFAULT 'pending',
                    reviewer_comment TEXT NOT NULL DEFAULT '',
                    reviewer_id TEXT NOT NULL DEFAULT '',
                    override_approved INTEGER NOT NULL DEFAULT 0,
                    override_reason TEXT NOT NULL DEFAULT '',
                    version INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL,
                    UNIQUE(run_id, section_id),
                    FOREIGN KEY(run_id) REFERENCES rfp_runs(run_id)
                );

                CREATE TABLE IF NOT EXISTS section_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    section_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    draft_markdown TEXT NOT NULL,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    gaps_json TEXT NOT NULL DEFAULT '[]',
                    guardrail_passed INTEGER NOT NULL DEFAULT 0,
                    guardrail_notes_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS review_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    rfp_filename TEXT NOT NULL DEFAULT '',
                    section_id TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reviewer_id TEXT NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    override_reason TEXT NOT NULL DEFAULT '',
                    decided_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    run_id TEXT,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'INFO',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )
            # Lightweight idempotent migrations for existing SQLite databases
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(documents)").fetchall()
            }
            for col_name, col_def in [
                ("technologies_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("allowed_sections_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("source_file", "TEXT NOT NULL DEFAULT ''"),
                ("content_hash", "TEXT NOT NULL DEFAULT ''"),
            ]:
                if col_name not in existing_cols:
                    conn.execute(
                        f"ALTER TABLE documents ADD COLUMN {col_name} {col_def}"
                    )

            sd_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(section_drafts)").fetchall()
            }
            for col_name, col_def in [
                ("reviewer_id", "TEXT NOT NULL DEFAULT ''"),
                ("override_approved", "INTEGER NOT NULL DEFAULT 0"),
                ("override_reason", "TEXT NOT NULL DEFAULT ''"),
                ("version", "INTEGER NOT NULL DEFAULT 1"),
            ]:
                if col_name not in sd_cols:
                    conn.execute(
                        f"ALTER TABLE section_drafts ADD COLUMN {col_name} {col_def}"
                    )

    # ------------------------------------------------------------------
    # Knowledge Base Documents
    # ------------------------------------------------------------------
    def register_document(
        self,
        *,
        doc_id: str,
        filename: str,
        doc_type: str,
        title: str,
        industry: str = "cross_industry",
        technologies: list[str] | None = None,
        team_scope: str = "all",
        confidentiality_level: str = "INTERNAL",
        outcome: str = "na",
        approval_tier: str = "INTERNAL",
        allowed_sections: list[str] | None = None,
        source_file: str = "",
        content_hash: str = "",
        is_synthetic: bool = True,
        chunk_count: int = 0,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    doc_id, filename, doc_type, title, industry, technologies_json,
                    team_scope, confidentiality_level, outcome, approval_tier,
                    allowed_sections_json, source_file, content_hash, is_synthetic,
                    chunk_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    filename=excluded.filename,
                    doc_type=excluded.doc_type,
                    title=excluded.title,
                    industry=excluded.industry,
                    technologies_json=excluded.technologies_json,
                    team_scope=excluded.team_scope,
                    confidentiality_level=excluded.confidentiality_level,
                    outcome=excluded.outcome,
                    approval_tier=excluded.approval_tier,
                    allowed_sections_json=excluded.allowed_sections_json,
                    source_file=excluded.source_file,
                    content_hash=excluded.content_hash,
                    is_synthetic=excluded.is_synthetic,
                    chunk_count=excluded.chunk_count
                """,
                (
                    doc_id,
                    filename,
                    doc_type,
                    title,
                    industry,
                    json.dumps(technologies or []),
                    team_scope,
                    confidentiality_level,
                    outcome,
                    approval_tier,
                    json.dumps(allowed_sections or []),
                    source_file,
                    content_hash,
                    1 if is_synthetic else 0,
                    chunk_count,
                    _utc_now(),
                ),
            )

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_documents(self, doc_type: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if doc_type:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE doc_type = ? ORDER BY created_at DESC",
                    (doc_type,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY doc_type, created_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def delete_document(self, doc_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))

    # ------------------------------------------------------------------
    # RFP Runs & Section Drafts
    # ------------------------------------------------------------------
    def create_run(
        self,
        *,
        run_id: str,
        rfp_filename: str,
        user_team_scope: str,
        user_clearance: str,
        client_name: str = "",
        rfp_title: str = "",
        status: str = "running",
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO rfp_runs (
                    run_id, rfp_filename, client_name, rfp_title,
                    user_team_scope, user_clearance, status,
                    overall_approval_tier, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'tier_2_lead', ?, ?)
                """,
                (
                    run_id,
                    rfp_filename,
                    client_name,
                    rfp_title,
                    user_team_scope,
                    user_clearance,
                    status,
                    now,
                    now,
                ),
            )

    def update_run(
        self,
        run_id: str,
        *,
        status: str | None = None,
        client_name: str | None = None,
        rfp_title: str | None = None,
        overall_approval_tier: str | None = None,
    ) -> None:
        fields: list[str] = ["updated_at = ?"]
        values: list[Any] = [_utc_now()]
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if client_name is not None:
            fields.append("client_name = ?")
            values.append(client_name)
        if rfp_title is not None:
            fields.append("rfp_title = ?")
            values.append(rfp_title)
        if overall_approval_tier is not None:
            fields.append("overall_approval_tier = ?")
            values.append(overall_approval_tier)

        values.append(run_id)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE rfp_runs SET {', '.join(fields)} WHERE run_id = ?",
                tuple(values),
            )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM rfp_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM rfp_runs ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_section_draft(
        self,
        *,
        run_id: str,
        section_id: str,
        section_title: str,
        section_type: str,
        draft_markdown: str,
        citations: list[dict[str, Any]],
        gaps: list[str],
        confidence_score: float,
        approval_tier: str,
        guardrail_passed: bool,
        guardrail_notes: list[dict[str, Any]],
        review_status: str = "pending",
        reviewer_comment: str = "",
    ) -> int:
        now = _utc_now()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT version FROM section_drafts WHERE run_id = ? AND section_id = ?",
                (run_id, section_id),
            ).fetchone()
            new_version = (int(row["version"]) + 1) if row else 1

            conn.execute(
                """
                INSERT INTO section_drafts (
                    run_id, section_id, section_title, section_type, draft_markdown,
                    citations_json, gaps_json, confidence_score, approval_tier,
                    guardrail_passed, guardrail_notes_json, review_status,
                    reviewer_comment, override_approved, override_reason, version, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '', ?, ?)
                ON CONFLICT(run_id, section_id) DO UPDATE SET
                    section_title=excluded.section_title,
                    section_type=excluded.section_type,
                    draft_markdown=excluded.draft_markdown,
                    citations_json=excluded.citations_json,
                    gaps_json=excluded.gaps_json,
                    confidence_score=excluded.confidence_score,
                    approval_tier=excluded.approval_tier,
                    guardrail_passed=excluded.guardrail_passed,
                    guardrail_notes_json=excluded.guardrail_notes_json,
                    review_status=excluded.review_status,
                    reviewer_comment=excluded.reviewer_comment,
                    override_approved=0,
                    override_reason='',
                    version=excluded.version,
                    updated_at=excluded.updated_at
                """,
                (
                    run_id,
                    section_id,
                    section_title,
                    section_type,
                    draft_markdown,
                    json.dumps(citations),
                    json.dumps(gaps),
                    confidence_score,
                    approval_tier,
                    1 if guardrail_passed else 0,
                    json.dumps(guardrail_notes),
                    review_status,
                    reviewer_comment,
                    new_version,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO section_versions (
                    run_id, section_id, version, draft_markdown,
                    citations_json, gaps_json, guardrail_passed, guardrail_notes_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    section_id,
                    new_version,
                    draft_markdown,
                    json.dumps(citations),
                    json.dumps(gaps),
                    1 if guardrail_passed else 0,
                    json.dumps(guardrail_notes),
                    now,
                ),
            )
            return new_version

    def get_section_versions(self, run_id: str, section_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM section_versions WHERE run_id = ? AND section_id = ? ORDER BY version DESC",
                (run_id, section_id),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["citations"] = json.loads(d.pop("citations_json", "[]"))
                d["gaps"] = json.loads(d.pop("gaps_json", "[]"))
                d["guardrail_notes"] = json.loads(d.pop("guardrail_notes_json", "[]"))
                d["guardrail_passed"] = bool(d["guardrail_passed"])
                out.append(d)
            return out

    def get_review_history(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM review_history WHERE run_id = ? ORDER BY id DESC",
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_section_drafts(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM section_drafts WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
            results: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["citations"] = json.loads(d.pop("citations_json", "[]"))
                d["gaps"] = json.loads(d.pop("gaps_json", "[]"))
                d["guardrail_notes"] = json.loads(d.pop("guardrail_notes_json", "[]"))
                d["guardrail_passed"] = bool(d["guardrail_passed"])
                d["override_approved"] = bool(d.get("override_approved", 0))
                results.append(d)
            return results

    def update_review_decision(
        self,
        *,
        run_id: str,
        section_id: str,
        review_status: str,
        reviewer_comment: str = "",
        edited_markdown: str | None = None,
        reviewer_id: str = "sales_reviewer",
        override_reason: str = "",
    ) -> None:
        now = _utc_now()
        if review_status not in {"approved", "revision_requested", "rejected"}:
            raise ValueError(
                f"Invalid review decision '{review_status}' for section '{section_id}'. "
                "Must be 'approved', 'revision_requested', or 'rejected'."
            )
        if review_status in {"revision_requested", "rejected"} and not reviewer_comment.strip():
            raise ValueError(
                f"A reviewer comment is mandatory when marking section '{section_id}' as '{review_status}'."
            )
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT guardrail_passed, review_status, reviewer_comment, override_reason FROM section_drafts WHERE run_id = ? AND section_id = ?",
                (run_id, section_id),
            ).fetchone()
            if not cur:
                raise ValueError(f"Section '{section_id}' not found for run '{run_id}'.")

            guard_passed = bool(cur["guardrail_passed"])
            override_flag = 0
            if review_status == "approved" and not guard_passed:
                if not override_reason.strip():
                    raise PermissionError(
                        f"Section '{section_id}' has critical guardrail violations and cannot be approved without an explicit override_reason."
                    )
                override_flag = 1

            run_row = conn.execute(
                "SELECT rfp_filename FROM rfp_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            rfp_filename = run_row["rfp_filename"] if run_row else ""

            if edited_markdown is not None:
                conn.execute(
                    """
                    UPDATE section_drafts
                    SET review_status = ?, reviewer_comment = ?, reviewer_id = ?,
                        override_approved = ?, override_reason = ?, draft_markdown = ?, updated_at = ?
                    WHERE run_id = ? AND section_id = ?
                    """,
                    (
                        review_status,
                        reviewer_comment,
                        reviewer_id,
                        override_flag,
                        override_reason.strip(),
                        edited_markdown,
                        now,
                        run_id,
                        section_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE section_drafts
                    SET review_status = ?, reviewer_comment = ?, reviewer_id = ?,
                        override_approved = ?, override_reason = ?, updated_at = ?
                    WHERE run_id = ? AND section_id = ?
                    """,
                    (
                        review_status,
                        reviewer_comment,
                        reviewer_id,
                        override_flag,
                        override_reason.strip(),
                        now,
                        run_id,
                        section_id,
                    ),
                )

            # Prevent accidental duplicate identical consecutive review_history records
            last_hist = conn.execute(
                "SELECT decision, comment, override_reason, reviewer_id FROM review_history WHERE run_id = ? AND section_id = ? ORDER BY id DESC LIMIT 1",
                (run_id, section_id),
            ).fetchone()
            if (
                not last_hist
                or last_hist["decision"] != review_status
                or last_hist["comment"] != reviewer_comment
                or last_hist["override_reason"] != override_reason.strip()
            ):
                conn.execute(
                    """
                    INSERT INTO review_history (
                        run_id, rfp_filename, section_id, decision, reviewer_id, comment, override_reason, decided_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        rfp_filename,
                        section_id,
                        review_status,
                        reviewer_id,
                        reviewer_comment,
                        override_reason.strip(),
                        now,
                    ),
                )

    # ------------------------------------------------------------------
    # Audit Logs (Sanitized — never logs API keys or full sensitive content)
    # ------------------------------------------------------------------
    @staticmethod
    def _sanitize_audit_details(details: dict[str, Any]) -> dict[str, Any]:
        redacted_keys = {"api_key", "openai_api_key", "gemini_api_key", "anthropic_api_key", "secret", "token", "password", "raw_text"}
        sanitized: dict[str, Any] = {}
        for k, v in details.items():
            if any(rk in k.lower() for rk in redacted_keys):
                sanitized[k] = "[REDACTED]"
            elif isinstance(v, str) and len(v) > 300:
                sanitized[k] = v[:300] + "...[truncated]"
            else:
                sanitized[k] = v
        return sanitized

    def log_audit(self, entry: AuditLogEntry) -> None:
        safe_details = self._sanitize_audit_details(entry.details)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, run_id, actor, action, severity, details_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.timestamp.isoformat(),
                    entry.run_id,
                    entry.actor,
                    entry.action,
                    entry.severity,
                    json.dumps(safe_details, default=str),
                ),
            )

    def get_audit_logs(
        self,
        *,
        run_id: str | None = None,
        severity: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if run_id:
            clauses.append("run_id = ?")
            params.append(run_id)
        if severity and severity != "ALL":
            clauses.append("severity = ?")
            params.append(severity)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM audit_logs {where_sql} ORDER BY log_id DESC LIMIT ?",
                tuple(params),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["details"] = json.loads(d.pop("details_json", "{}"))
                out.append(d)
            return out
