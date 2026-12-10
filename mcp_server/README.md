# RFPilot Custom MCP Server (`rfpilot-knowledge-server`)

Built with the official Python MCP SDK (`mcp.server.mcpserver.MCPServer`) over `stdio` transport.

## Exposed Tools
1. `search_past_rfps(query, section_type, outcome, team_scope, user_clearance, top_k)`
2. `search_case_studies(query, industry, team_scope, user_clearance, top_k)`
3. `get_company_capabilities(query, team_scope, user_clearance, include_security, top_k)`
4. `get_win_loss_status(team_scope, user_clearance, industry)`
5. `check_document_approval(document_id, team_scope, user_clearance)`
6. `get_document_details(document_id, team_scope, user_clearance)`

Every tool validates `team_scope` and `user_clearance` (`PUBLIC < INTERNAL < RESTRICTED`), blocks unauthorized access to `RESTRICTED` documents, and records an immutable audit event in SQLite.

## How to Start Standalone (stdio)
```bash
source .venv/bin/activate
PYTHONPATH=src:. python -m mcp_server.server
```

## How to Inspect with MCP Inspector
```bash
PYTHONPATH=src:. npx @modelcontextprotocol/inspector .venv/bin/python -m mcp_server.server
```
This opens the MCP Inspector web UI where you can list all 6 tools, inspect their JSON schemas, and invoke them interactively.
