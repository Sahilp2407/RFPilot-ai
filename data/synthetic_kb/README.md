# TechNova Solutions — Synthetic Enterprise Response Library

> **Disclaimer:** All documents in this directory belong to **TechNova Solutions**, a fictional demonstration company created solely to demonstrate and evaluate **RFPilot AI**. None of these files represent real Accenture documents, real clients, or actual engagements.

## Directory Organization

```text
data/synthetic_kb/
├── manifest.json                 # Master metadata registry for all 18 KB documents
├── README.md                     # This documentation file
├── past_wins/                    # 5 previous winning RFP responses (PDF & DOCX)
├── past_losses/                  # 3 previous losing RFP post-mortems (PDF & DOCX)
├── case_studies/                 # 5 detailed client case studies (PDF & DOCX)
├── capabilities/                 # 3 company capability & commercial policy docs (PDF & DOCX)
└── security_compliance/          # 2 security & compliance baseline/exception docs (PDF & DOCX)
```

Separate evaluation RFPs and ground-truth outlines are stored in:
- `eval/sample_rfps/` — 5 evaluation RFPs (3 DOCX, 2 PDF)
- `eval/ground_truth/` — 5 JSON structural & citation ground-truth outlines

## Document Metadata Schema (`manifest.json`)

Every document in `manifest.json` includes the following fields:

| Field | Type | Description |
| :--- | :--- | :--- |
| `document_id` | `string` | Unique identifier (e.g., `TN-WIN-001`, `TN-CS-002`, `TN-CAP-003`) |
| `title` | `string` | Human-readable document title |
| `document_type` | `string` | One of: `past_win`, `past_loss`, `case_study`, `capability`, `security_compliance` |
| `industry` | `string` | Target industry (`financial_services`, `retail`, `manufacturing`, `energy_utilities`, `healthcare`, `public_sector`, `cross_industry`) |
| `technologies` | `list[string]` | Verified technologies, platforms, and standards covered in the document |
| `outcome` | `string` | `won`, `lost`, or `na` |
| `approval_tier` | `string` | Access & governance tier: `PUBLIC`, `INTERNAL`, or `RESTRICTED` |
| `team_scope` | `string` | Practice scope: `cloud`, `data_ai`, `cybersecurity`, `erp`, or `all` |
| `allowed_sections` | `list[string]` | Normalized RFP section types where this document is approved for citation |
| `source_file` | `string` | Relative path to the PDF or DOCX file under `data/synthetic_kb/` |

## Approval-Tier Access Policy

RFPilot AI enforces a strict hierarchical clearance policy at the **ChromaDB pre-retrieval filter** and **MCP server** boundary (`can_user_access_tier`):

| User Clearance | Accessible Documents | Proposal Review Requirement |
| :--- | :--- | :--- |
| **`PUBLIC`** (Rank 0) | `PUBLIC` only | Standard automated grounding check |
| **`INTERNAL`** (Rank 1) | `PUBLIC` + `INTERNAL` | Practice Lead review required before external export |
| **`RESTRICTED`** (Rank 2) | `PUBLIC` + `INTERNAL` + `RESTRICTED` | Executive & Legal sign-off required before external export |

Additionally, `team_scope` filtering ensures a user in a specific practice (e.g., `cloud`) only retrieves documents tagged for that practice or `all`.
