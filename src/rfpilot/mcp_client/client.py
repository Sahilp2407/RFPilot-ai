"""Async/Sync MCP stdio client bridge for calling rfpilot-knowledge-server tools from LangGraph."""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from rfpilot.config import PROJECT_ROOT
from rfpilot.schemas.rfp import RetrievedChunk


def _run_coro_sync(coro: Any) -> Any:
    """Execute an async coroutine safely even if called from an active event loop (e.g., Streamlit)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class MCPKnowledgeClient:
    """Client that connects to the custom RFPilot MCPServer over stdio."""

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root or PROJECT_ROOT

    def _server_params(self) -> StdioServerParameters:
        env = os.environ.copy()
        src_dir = str(self.project_root / "src")
        root_dir = str(self.project_root)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join(
            [p for p in [src_dir, root_dir, existing_pp] if p]
        )
        return StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            env=env,
            cwd=str(self.project_root),
        )

    @staticmethod
    def _parse_tool_result(result: Any) -> Any:
        """Extract JSON payload from MCP CallToolResult."""
        if getattr(result, "is_error", False) or getattr(result, "isError", False):
            texts = [getattr(c, "text", str(c)) for c in (result.content or [])]
            raise RuntimeError(f"MCP tool error: {' '.join(texts)}")

        texts: list[str] = []
        for item in result.content or []:
            text = getattr(item, "text", None)
            if text:
                texts.append(text)
        if not texts:
            return []
        if len(texts) == 1:
            try:
                return json.loads(texts[0])
            except json.JSONDecodeError:
                return texts[0]
        parsed_items: list[Any] = []
        for t in texts:
            try:
                parsed_items.append(json.loads(t))
            except json.JSONDecodeError:
                parsed_items.append(t)
        return parsed_items

    async def acall_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Invoke an MCP tool asynchronously via stdio_client + ClientSession."""
        params = self._server_params()
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
        return self._parse_tool_result(result)

    async def alist_tools(self) -> list[str]:
        """List available tool names from the MCP server."""
        params = self._server_params()
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                resp = await session.list_tools()
                return [t.name for t in resp.tools]

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Synchronous wrapper around acall_tool."""
        return _run_coro_sync(self.acall_tool(tool_name, arguments))

    def list_tools(self) -> list[str]:
        """Synchronous wrapper around alist_tools."""
        return _run_coro_sync(self.alist_tools())

    async def aretrieve_section_evidence(
        self,
        *,
        query: str,
        section_type: str,
        industry: str,
        team_scope: str,
        max_confidentiality: str,
    ) -> dict[str, list[RetrievedChunk]]:
        """Query past wins, past losses, case studies, and capabilities in one MCP session."""
        params = self._server_params()
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                wins_raw = self._parse_tool_result(
                    await session.call_tool(
                        "search_past_rfps",
                        {
                            "query": query,
                            "section_type": section_type,
                            "outcome": "won",
                            "team_scope": team_scope,
                            "user_clearance": max_confidentiality,
                            "top_k": 3,
                        },
                    )
                )
                losses_raw = self._parse_tool_result(
                    await session.call_tool(
                        "search_past_rfps",
                        {
                            "query": query,
                            "section_type": section_type,
                            "outcome": "lost",
                            "team_scope": team_scope,
                            "user_clearance": max_confidentiality,
                            "top_k": 2,
                        },
                    )
                )
                cs_raw = self._parse_tool_result(
                    await session.call_tool(
                        "search_case_studies",
                        {
                            "query": query,
                            "industry": industry,
                            "team_scope": team_scope,
                            "user_clearance": max_confidentiality,
                            "top_k": 2,
                        },
                    )
                )
                cap_raw = self._parse_tool_result(
                    await session.call_tool(
                        "get_company_capabilities",
                        {
                            "query": query,
                            "team_scope": team_scope,
                            "user_clearance": max_confidentiality,
                            "include_security": True,
                            "top_k": 3,
                        },
                    )
                )

        def _to_chunks(raw: Any) -> list[RetrievedChunk]:
            items = raw.get("results", []) if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                return []
            return [RetrievedChunk.model_validate(item) for item in items]

        return {
            "past_wins": _to_chunks(wins_raw),
            "past_losses": _to_chunks(losses_raw),
            "case_studies": _to_chunks(cs_raw),
            "capabilities": _to_chunks(cap_raw),
        }

    def retrieve_section_evidence(
        self,
        *,
        query: str,
        section_type: str,
        industry: str,
        team_scope: str,
        max_confidentiality: str,
    ) -> dict[str, list[RetrievedChunk]]:
        """Synchronous wrapper for retrieving all section evidence via MCP."""
        return _run_coro_sync(
            self.aretrieve_section_evidence(
                query=query,
                section_type=section_type,
                industry=industry,
                team_scope=team_scope,
                max_confidentiality=max_confidentiality,
            )
        )

    async def aretrieve_all_sections_evidence(
        self,
        *,
        section_queries: list[dict[str, str]],
        industry: str,
        team_scope: str,
        max_confidentiality: str,
    ) -> dict[str, dict[str, list[RetrievedChunk]]]:
        """Retrieve evidence for all RFP sections in a single stdio MCP session."""
        def _to_chunks(raw: Any) -> list[RetrievedChunk]:
            items = raw.get("results", []) if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                return []
            return [RetrievedChunk.model_validate(item) for item in items]

        out: dict[str, dict[str, list[RetrievedChunk]]] = {}
        params = self._server_params()
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                for item in section_queries:
                    sec_id = item["section_id"]
                    query = item["query"]
                    sec_type = item["section_type"]

                    wins_raw = self._parse_tool_result(
                        await session.call_tool(
                            "search_past_rfps",
                            {
                                "query": query,
                                "section_type": sec_type,
                                "outcome": "won",
                                "team_scope": team_scope,
                                "user_clearance": max_confidentiality,
                                "top_k": 3,
                            },
                        )
                    )
                    losses_raw = self._parse_tool_result(
                        await session.call_tool(
                            "search_past_rfps",
                            {
                                "query": query,
                                "section_type": sec_type,
                                "outcome": "lost",
                                "team_scope": team_scope,
                                "user_clearance": max_confidentiality,
                                "top_k": 2,
                            },
                        )
                    )
                    cs_raw = self._parse_tool_result(
                        await session.call_tool(
                            "search_case_studies",
                            {
                                "query": query,
                                "industry": industry,
                                "team_scope": team_scope,
                                "user_clearance": max_confidentiality,
                                "top_k": 2,
                            },
                        )
                    )
                    cap_raw = self._parse_tool_result(
                        await session.call_tool(
                            "get_company_capabilities",
                            {
                                "query": query,
                                "team_scope": team_scope,
                                "user_clearance": max_confidentiality,
                                "include_security": True,
                                "top_k": 3,
                            },
                        )
                    )
                    out[sec_id] = {
                        "past_wins": _to_chunks(wins_raw),
                        "past_losses": _to_chunks(losses_raw),
                        "case_studies": _to_chunks(cs_raw),
                        "capabilities": _to_chunks(cap_raw),
                    }
        return out

    def retrieve_all_sections_evidence(
        self,
        *,
        section_queries: list[dict[str, str]],
        industry: str,
        team_scope: str,
        max_confidentiality: str,
    ) -> dict[str, dict[str, list[RetrievedChunk]]]:
        """Synchronous wrapper for single-session multi-section MCP retrieval."""
        return _run_coro_sync(
            self.aretrieve_all_sections_evidence(
                section_queries=section_queries,
                industry=industry,
                team_scope=team_scope,
                max_confidentiality=max_confidentiality,
            )
        )
