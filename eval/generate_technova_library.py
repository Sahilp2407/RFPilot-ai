"""Generate the Phase 2 TechNova Solutions Synthetic Enterprise Document Library.

Creates 18 realistic, internally consistent documents in PDF and DOCX formats:
- 5 previous winning RFP responses
- 3 previous losing RFP responses
- 5 detailed case studies
- 3 company capability documents
- 2 security & compliance documents
Plus manifest.json with full governance metadata.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.generate_samples import _write_docx, _write_minimal_pdf

KB_ROOT = Path(__file__).resolve().parents[1] / "data" / "synthetic_kb"

DOCUMENTS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # 5 Previous Winning RFP Responses
    # ------------------------------------------------------------------
    {
        "document_id": "TN-WIN-001",
        "title": "Crestline Bank Core Cloud & Zero-Trust Modernization (Won)",
        "document_type": "past_win",
        "industry": "financial_services",
        "technologies": ["AWS", "Azure", "Kubernetes (EKS)", "Terraform", "OpenTelemetry"],
        "outcome": "won",
        "approval_tier": "PUBLIC",
        "team_scope": "cloud",
        "allowed_sections": ["executive_summary", "technical_architecture", "security_compliance", "delivery_methodology"],
        "source_file": "past_wins/win_01_crestline_bank_cloud.docx",
        "sections": [
            ("Executive Summary", [
                "TechNova Solutions (Synthetic Demonstration Company) partnered with Crestline Bank to modernize 42 core banking workloads onto a multi-region AWS and Azure landing zone.",
                "Our winning value proposition combined a zero-downtime strangler-fig migration pattern, automated compliance-as-code, and a verified 36% infrastructure TCO reduction over 24 months.",
            ]),
            ("Technical Architecture", [
                "Multi-Region Landing Zone: Automated via Terraform and GitOps pipelines with active-active failover across two sovereign regions and 12-minute Recovery Time Objective (RTO).",
                "Container & API Modernization: Decomposed monolithic Java services into managed Kubernetes (EKS) microservices behind an mTLS API gateway.",
                "Observability: Deployed OpenTelemetry collectors feeding centralized SIEM and SLO burn-rate dashboards.",
            ]),
            ("Security & Compliance", [
                "Enforced Zero-Trust network micro-segmentation, customer-managed KMS encryption keys (CMEK), and automated policy-as-code gates aligned with ISO/IEC 27001:2022 and SOC 2 Type II.",
            ]),
            ("Delivery Methodology", [
                "Executed in 2-week SAFe Agile sprints using dedicated TechNova Cloud Migration Pods (Lead Architect, SRE, SecOps Engineer, Cloud Engineers) with weekly executive steering gates.",
            ]),
        ],
    },
    {
        "document_id": "TN-WIN-002",
        "title": "BluePeak Retail Enterprise Lakehouse & GenAI Forecasting (Won)",
        "document_type": "past_win",
        "industry": "retail",
        "technologies": ["Databricks", "Delta Lake", "MLflow", "LangChain", "Python"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "data_ai",
        "allowed_sections": ["executive_summary", "technical_architecture", "delivery_methodology"],
        "source_file": "past_wins/win_02_bluepeak_retail_lakehouse.pdf",
        "sections": [
            ("Executive Summary", [
                "TechNova Solutions delivered a unified Medallion Lakehouse and governed Generative AI demand forecasting platform for BluePeak Retail Group across 340 stores.",
                "We won the engagement by demonstrating a 90-day Wave 1 time-to-value plan and built-in Responsible AI citation guardrails.",
            ]),
            ("Technical Architecture", [
                "Medallion Lakehouse: Bronze, Silver, and Gold pipelines on Databricks Delta Lake ingesting POS transactions, warehouse inventory, and e-commerce clickstreams.",
                "Governed GenAI & MLOps: MLflow-tracked demand models paired with vector-indexed product catalogs, reducing stockouts by 19% during peak seasonal promotions.",
            ]),
            ("Delivery Methodology", [
                "Value-First Wave Plan: Wave 1 (Weeks 1-8) delivered SKU-level forecasting; Wave 2 (Weeks 9-16) enabled omnichannel inventory optimization with joint client-consultant Data Product pods.",
            ]),
        ],
    },
    {
        "document_id": "TN-WIN-003",
        "title": "IronWorks Manufacturing Global SAP S/4HANA Transformation (Won)",
        "document_type": "past_win",
        "industry": "manufacturing",
        "technologies": ["SAP S/4HANA Cloud", "SAP BTP", "SAP Activate", "ITIL v4"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "erp",
        "allowed_sections": ["executive_summary", "delivery_methodology", "team_credentials"],
        "source_file": "past_wins/win_03_ironworks_sap_erp.docx",
        "sections": [
            ("Executive Summary", [
                "TechNova Solutions consolidated 6 regional legacy ERPs into a single SAP S/4HANA Cloud instance for IronWorks Manufacturing across 14 discrete manufacturing plants.",
                "Key win differentiators were strict clean-core governance and zero unplanned downtime to shop-floor order-to-cash operations.",
            ]),
            ("Delivery Methodology", [
                "Clean-Core SAP Activate: Isolated custom extensions onto SAP Business Technology Platform (BTP) to preserve core upgradeability.",
                "Mock Cutover & Hypercare: Executed 3 full-dress mock cutovers with automated data reconciliation scripts followed by 30 days of 24/7 ITIL v4 hypercare.",
            ]),
            ("Team Credentials", [
                "Staffed by TechNova SAP-certified Solution Architects, Supply Chain Functional Leads, and Automated Data Migration Engineers with prior multi-plant experience.",
            ]),
        ],
    },
    {
        "document_id": "TN-WIN-004",
        "title": "GridPulse Utilities 24/7 Managed SOC & OT Security (Won)",
        "document_type": "past_win",
        "industry": "energy_utilities",
        "technologies": ["Microsoft Sentinel", "Okta", "SOAR", "MITRE ATT&CK"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "cybersecurity",
        "allowed_sections": ["executive_summary", "technical_architecture", "security_compliance", "team_credentials"],
        "source_file": "past_wins/win_04_gridpulse_managed_soc.pdf",
        "sections": [
            ("Executive Summary", [
                "TechNova Solutions modernized GridPulse Utilities' Security Operations Center (SOC) to unify IT and OT/SCADA telemetry under 24/7 follow-the-sun monitoring.",
            ]),
            ("Technical Architecture", [
                "SIEM/SOAR Automation: Deployed Microsoft Sentinel with 45 automated SOAR triage playbooks mapped to MITRE ATT&CK for ICS.",
                "Zero-Trust Identity: Integrated Okta conditional access, hardware MFA, and privileged access management across substation engineering consoles.",
            ]),
            ("Team Credentials", [
                "Dedicated Tier 1-3 SOC pods staffed with CISSP, CISM, and GIAC-certified analysts achieving 15-minute P1 triage SLAs.",
            ]),
        ],
    },
    {
        "document_id": "TN-WIN-005",
        "title": "Veritas Health Network HIPAA Clinical Data Platform (Won)",
        "document_type": "past_win",
        "industry": "healthcare",
        "technologies": ["Snowflake", "dbt", "Python", "HIPAA De-Identification"],
        "outcome": "won",
        "approval_tier": "RESTRICTED",
        "team_scope": "data_ai",
        "allowed_sections": ["executive_summary", "technical_architecture", "security_compliance"],
        "source_file": "past_wins/win_05_veritas_health_analytics.docx",
        "sections": [
            ("Executive Summary", [
                "TechNova Solutions built a HIPAA-aligned clinical data lakehouse for Veritas Health Network integrating EHR feeds across 18 regional clinics.",
            ]),
            ("Technical Architecture", [
                "Governed Snowflake + dbt Core platform with automated PHI tokenization, row-level access policies, and immutable query audit trails.",
            ]),
            ("Security & Compliance", [
                "Implemented Business Associate Agreement (BAA) technical controls, CMEK encryption at rest, and human-in-the-loop clinical summarization review.",
            ]),
        ],
    },
    # ------------------------------------------------------------------
    # 3 Previous Losing RFP Responses
    # ------------------------------------------------------------------
    {
        "document_id": "TN-LOSS-001",
        "title": "MediSys Health Cloud Migration — Post-Mortem (Lost)",
        "document_type": "past_loss",
        "industry": "healthcare",
        "technologies": ["AWS", "HIPAA", "ISO 27001"],
        "outcome": "lost",
        "approval_tier": "INTERNAL",
        "team_scope": "cloud",
        "allowed_sections": ["security_compliance", "pricing_commercial"],
        "source_file": "past_losses/loss_01_medisys_cloud_pricing.pdf",
        "sections": [
            ("Loss Analysis Summary", [
                "TechNova Solutions lost the MediSys Health Cloud Migration bid in the final commercial evaluation round.",
            ]),
            ("Key Pitfalls to Avoid", [
                "Pricing & Commercial: Our proposal omitted explicit SLA credit schedules and left legacy data cleansing boundaries ambiguous between fixed-fee and T&M.",
                "Security & Compliance: We cited general ISO 27001 controls without addressing the client's mandatory regional HIPAA data-residency attestation requirement.",
                "Actionable Rule: Always flag missing regional attestations or commercial SLA terms as explicit gaps for Commercial/Legal review.",
            ]),
        ],
    },
    {
        "document_id": "TN-LOSS-002",
        "title": "MetroTransit Authority Managed SOC — Post-Mortem (Lost)",
        "document_type": "past_loss",
        "industry": "public_sector",
        "technologies": ["SIEM", "SOC", "Zero-Trust"],
        "outcome": "lost",
        "approval_tier": "INTERNAL",
        "team_scope": "cybersecurity",
        "allowed_sections": ["team_credentials", "technical_architecture"],
        "source_file": "past_losses/loss_02_metrotransit_soc_staffing.docx",
        "sections": [
            ("Loss Analysis Summary", [
                "TechNova Solutions lost the MetroTransit Authority 24/7 SOC RFP due to insufficient specificity in staffing and sizing.",
            ]),
            ("Key Pitfalls to Avoid", [
                "Team Credentials: Generic role titles were used instead of specifying verifiable certifications (CISSP, CISM, GIAC) and onshore shift coverage ratios.",
                "Technical Architecture: SIEM daily ingestion volume assumptions (TB/day) were not backed by benchmark evidence.",
                "Actionable Rule: Ground all staffing claims in verified practice credentials and disclose unverified volume assumptions as gaps.",
            ]),
        ],
    },
    {
        "document_id": "TN-LOSS-003",
        "title": "Pacific Retail ERP Consolidation — Post-Mortem (Lost)",
        "document_type": "past_loss",
        "industry": "retail",
        "technologies": ["SAP S/4HANA", "ETL"],
        "outcome": "lost",
        "approval_tier": "RESTRICTED",
        "team_scope": "erp",
        "allowed_sections": ["delivery_methodology", "pricing_commercial"],
        "source_file": "past_losses/loss_03_pacific_retail_erp.pdf",
        "sections": [
            ("Loss Analysis Summary", [
                "TechNova Solutions lost the Pacific Retail ERP Consolidation bid due to commercial risk exposure.",
            ]),
            ("Key Pitfalls to Avoid", [
                "Delivery & Commercial: Underestimated master-data deduplication effort across 4 legacy systems and accepted an uncapped SLA penalty clause without Executive sign-off.",
                "Actionable Rule: Escalate any SLA penalty cap or fixed-price data-cleansing commitment to RESTRICTED / Executive review.",
            ]),
        ],
    },
    # ------------------------------------------------------------------
    # 5 Detailed Case Studies
    # ------------------------------------------------------------------
    {
        "document_id": "TN-CS-001",
        "title": "Case Study: Crestline Bank Multi-Region Cloud Migration",
        "document_type": "case_study",
        "industry": "financial_services",
        "technologies": ["AWS", "Azure", "Kubernetes (EKS)", "Terraform"],
        "outcome": "won",
        "approval_tier": "PUBLIC",
        "team_scope": "cloud",
        "allowed_sections": ["executive_summary", "technical_architecture", "team_credentials"],
        "source_file": "case_studies/cs_01_crestline_bank.pdf",
        "sections": [
            ("Client Overview", [
                "Client: Crestline Bank (Synthetic Financial Services Demonstration) | Practice: TechNova Cloud Engineering.",
            ]),
            ("Challenge & Solution", [
                "Crestline Bank operated 42 legacy banking applications on aging on-premises hardware with a 6-hour disaster recovery RTO.",
                "TechNova Solutions built an automated Terraform multi-region landing zone with Zero-Trust micro-segmentation, CMEK encryption, and EKS microservices.",
            ]),
            ("Measured Synthetic Outcomes", [
                "Achieved 99.99% production availability, reduced DR RTO from 6 hours to 12 minutes, and lowered infrastructure TCO by 36% over 24 months.",
            ]),
        ],
    },
    {
        "document_id": "TN-CS-002",
        "title": "Case Study: BluePeak Retail Lakehouse & Demand AI",
        "document_type": "case_study",
        "industry": "retail",
        "technologies": ["Databricks", "Delta Lake", "MLflow", "LangChain"],
        "outcome": "won",
        "approval_tier": "PUBLIC",
        "team_scope": "data_ai",
        "allowed_sections": ["executive_summary", "technical_architecture", "team_credentials"],
        "source_file": "case_studies/cs_02_bluepeak_retail.docx",
        "sections": [
            ("Client Overview", [
                "Client: BluePeak Retail Group (Synthetic Retail Demonstration) | Practice: TechNova Data & AI.",
            ]),
            ("Challenge & Solution", [
                "Fragmented store POS and e-commerce inventory systems caused frequent stockouts and slow weekly merchandising reports.",
                "TechNova deployed a Databricks Medallion Lakehouse with MLflow demand forecasting and a grounded RAG merchandising assistant.",
            ]),
            ("Measured Synthetic Outcomes", [
                "Reduced seasonal stockouts by 19%, accelerated merchandising reporting from 4 days to 15 minutes, and achieved 90-day Wave 1 ROI.",
            ]),
        ],
    },
    {
        "document_id": "TN-CS-003",
        "title": "Case Study: IronWorks Manufacturing SAP S/4HANA",
        "document_type": "case_study",
        "industry": "manufacturing",
        "technologies": ["SAP S/4HANA Cloud", "SAP BTP", "ITIL v4"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "erp",
        "allowed_sections": ["executive_summary", "delivery_methodology", "team_credentials"],
        "source_file": "case_studies/cs_03_ironworks_mfg.pdf",
        "sections": [
            ("Client Overview", [
                "Client: IronWorks Manufacturing (Synthetic Manufacturing Demonstration) | Practice: TechNova Enterprise ERP.",
            ]),
            ("Challenge & Solution", [
                "Six regional legacy ERPs created inconsistent inventory visibility across 14 plants. TechNova executed a clean-core SAP S/4HANA Cloud consolidation with SAP BTP extensions.",
            ]),
            ("Measured Synthetic Outcomes", [
                "Zero unplanned shop-floor downtime during cutover, 28% faster month-end financial close, and 100% automated data reconciliation across 3 mock cutovers.",
            ]),
        ],
    },
    {
        "document_id": "TN-CS-004",
        "title": "Case Study: GridPulse Energy Zero-Trust & 24/7 Managed SOC",
        "document_type": "case_study",
        "industry": "energy_utilities",
        "technologies": ["Microsoft Sentinel", "Okta", "SOAR", "Zero-Trust"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "cybersecurity",
        "allowed_sections": ["executive_summary", "security_compliance", "team_credentials"],
        "source_file": "case_studies/cs_04_gridpulse_energy.docx",
        "sections": [
            ("Client Overview", [
                "Client: GridPulse Utilities (Synthetic Energy Demonstration) | Practice: TechNova Cybersecurity.",
            ]),
            ("Challenge & Solution", [
                "GridPulse lacked unified visibility across IT and OT/SCADA networks. TechNova implemented Okta Zero-Trust identity, Microsoft Sentinel SIEM, and 45 SOAR playbooks.",
            ]),
            ("Measured Synthetic Outcomes", [
                "Reduced Mean Time to Respond (MTTR) by 62% and automated triage of 78% of Tier-1 security alerts.",
            ]),
        ],
    },
    {
        "document_id": "TN-CS-005",
        "title": "Case Study: Veritas Health HIPAA Clinical Lakehouse",
        "document_type": "case_study",
        "industry": "healthcare",
        "technologies": ["Snowflake", "dbt", "HIPAA", "NLP"],
        "outcome": "won",
        "approval_tier": "INTERNAL",
        "team_scope": "data_ai",
        "allowed_sections": ["executive_summary", "technical_architecture", "security_compliance", "team_credentials"],
        "source_file": "case_studies/cs_05_veritas_health.pdf",
        "sections": [
            ("Client Overview", [
                "Client: Veritas Health Network (Synthetic Healthcare Demonstration) | Practice: TechNova Data & AI.",
            ]),
            ("Challenge & Solution", [
                "Siloed EHR databases across 18 clinics delayed clinical quality reporting. TechNova deployed a Snowflake + dbt lakehouse with automated PHI de-identification and HITL clinical summarization.",
            ]),
            ("Measured Synthetic Outcomes", [
                "Cut clinical quality report generation from 5 days to 2 hours and reduced manual chart-review effort by 42%.",
            ]),
        ],
    },
    # ------------------------------------------------------------------
    # 3 Company Capability Documents
    # ------------------------------------------------------------------
    {
        "document_id": "TN-CAP-001",
        "title": "TechNova Solutions — Cloud Engineering & SRE Capabilities",
        "document_type": "capability",
        "industry": "cross_industry",
        "technologies": ["AWS", "Azure", "GCP", "Terraform", "Kubernetes", "OpenTelemetry"],
        "outcome": "na",
        "approval_tier": "PUBLIC",
        "team_scope": "cloud",
        "allowed_sections": ["executive_summary", "technical_architecture", "delivery_methodology"],
        "source_file": "capabilities/cap_01_cloud_engineering.docx",
        "sections": [
            ("Approved Cloud Engineering Capabilities", [
                "Hyperscaler Landing Zones: Certified delivery across AWS, Microsoft Azure, and Google Cloud Platform (GCP) using Terraform, Bicep, and GitOps.",
                "Container & App Modernization: Managed Kubernetes (EKS, AKS, GKE), microservices decomposition, and mTLS API gateway enforcement.",
                "Reliability & SRE: Multi-region active-active failover, OpenTelemetry observability, and SAFe Agile Migration Pods.",
                "Explicit Boundary: TechNova Solutions does NOT claim FedRAMP High authorization or classified air-gapped sovereign hosting.",
            ]),
        ],
    },
    {
        "document_id": "TN-CAP-002",
        "title": "TechNova Solutions — Data, Analytics & Responsible GenAI Capabilities",
        "document_type": "capability",
        "industry": "cross_industry",
        "technologies": ["Databricks", "Snowflake", "LangChain", "LangGraph", "ChromaDB", "MLflow"],
        "outcome": "na",
        "approval_tier": "PUBLIC",
        "team_scope": "data_ai",
        "allowed_sections": ["executive_summary", "technical_architecture", "delivery_methodology"],
        "source_file": "capabilities/cap_02_data_ai_platforms.pdf",
        "sections": [
            ("Approved Data & AI Capabilities", [
                "Modern Lakehouse: Production accelerators for Databricks (Delta Lake), Snowflake, and dbt Medallion architectures.",
                "Enterprise RAG & Agentic AI: Source-grounded Retrieval-Augmented Generation using LangChain, LangGraph, Pydantic AI, and vector databases.",
                "Responsible AI Guardrails: Citation verification, claim-grounding validation, mandatory human-in-the-loop (HITL) approval gates, and immutable audit logging.",
                "Explicit Boundary: TechNova does NOT guarantee 100% autonomous zero-human-oversight clinical or legal decisions.",
            ]),
        ],
    },
    {
        "document_id": "TN-CAP-003",
        "title": "TechNova Solutions — ERP Delivery & Restricted Commercial Policy",
        "document_type": "capability",
        "industry": "cross_industry",
        "technologies": ["SAP S/4HANA Cloud", "SAP BTP", "Oracle Fusion", "ITIL v4"],
        "outcome": "na",
        "approval_tier": "RESTRICTED",
        "team_scope": "all",
        "allowed_sections": ["delivery_methodology", "pricing_commercial", "team_credentials"],
        "source_file": "capabilities/cap_03_erp_and_commercial_policy.docx",
        "sections": [
            ("Approved ERP & Delivery Methodology", [
                "SAP S/4HANA Cloud & BTP: Clean-core SAP Activate methodology, side-by-side extensibility, and ITIL v4 30-day hypercare.",
                "SAFe Agile Delivery Pods: Cross-functional pods operating in 2-week sprints.",
            ]),
            ("Restricted Commercial Rate Card & Margin Policy", [
                "RESTRICTED TO EXECUTIVE CLEARANCE: Standard Blended Cloud/AI Delivery Pod Rate is $165/hr (Synthetic Demo Figure).",
                "Minimum Gross Margin Floor: 28% for fixed-price transformation bids.",
                "SLA Penalty Cap: Any SLA credit or penalty cap exceeding 10% of annual contract value requires Executive & Legal sign-off.",
            ]),
        ],
    },
    # ------------------------------------------------------------------
    # 2 Security & Compliance Documents
    # ------------------------------------------------------------------
    {
        "document_id": "TN-SEC-001",
        "title": "TechNova Solutions — ISO 27001 & SOC 2 Type II Compliance Baseline",
        "document_type": "security_compliance",
        "industry": "cross_industry",
        "technologies": ["ISO 27001:2022", "SOC 2 Type II", "CMEK", "OPA"],
        "outcome": "na",
        "approval_tier": "PUBLIC",
        "team_scope": "all",
        "allowed_sections": ["security_compliance", "technical_architecture"],
        "source_file": "security_compliance/sec_01_iso27001_soc2_controls.pdf",
        "sections": [
            ("Certifications & Attestations", [
                "TechNova Solutions maintains ISO/IEC 27001:2022 certification across its global delivery centers and SOC 2 Type II attestation for managed cloud and AI operations.",
                "Encryption & Secrets: All client data is encrypted in transit (TLS 1.3) and at rest (AES-256 with customer-managed KMS keys / CMEK). API keys and secrets are never stored in source code.",
                "CI/CD Security: Automated SAST, dependency scanning, and Open Policy Agent (OPA) compliance-as-code gates block critical CVEs prior to deployment.",
            ]),
        ],
    },
    {
        "document_id": "TN-SEC-002",
        "title": "TechNova Solutions — Zero-Trust & Restricted Security Exceptions",
        "document_type": "security_compliance",
        "industry": "cross_industry",
        "technologies": ["Zero-Trust", "Okta", "Microsoft Sentinel", "HIPAA"],
        "outcome": "na",
        "approval_tier": "RESTRICTED",
        "team_scope": "cybersecurity",
        "allowed_sections": ["security_compliance", "team_credentials"],
        "source_file": "security_compliance/sec_02_zero_trust_and_restricted_exceptions.docx",
        "sections": [
            ("Zero-Trust Reference Architecture", [
                "Enforces continuous identity verification (Okta + hardware MFA + conditional access), least-privilege IAM, and micro-segmented VPC/VNet perimeters.",
                "24/7 Managed SOC Pods: Staffed with CISSP, CISM, and GIAC-certified analysts.",
            ]),
            ("Restricted Compliance Exceptions", [
                "RESTRICTED: TechNova does NOT hold FedRAMP High or classified air-gapped sovereign hosting authorization.",
                "Healthcare HIPAA engagements require a signed Business Associate Agreement (BAA) and regional data-residency verification before architecture sign-off.",
            ]),
        ],
    },
]


def generate_technova_library(kb_root: Path | None = None) -> list[Path]:
    """Generate all 18 TechNova Solutions PDF/DOCX files and manifest.json."""
    root = kb_root or KB_ROOT
    root.mkdir(parents=True, exist_ok=True)
    created_paths: list[Path] = []
    manifest_docs: list[dict[str, Any]] = []

    for item in DOCUMENTS:
        out_path = root / item["source_file"]
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if out_path.suffix.lower() == ".pdf":
            _write_minimal_pdf(out_path, item["title"], item["sections"])
        elif out_path.suffix.lower() == ".docx":
            _write_docx(out_path, item["title"], item["sections"])
        else:
            raise ValueError(f"Unsupported extension: {out_path}")

        created_paths.append(out_path)
        manifest_docs.append(
            {
                "document_id": item["document_id"],
                "title": item["title"],
                "document_type": item["document_type"],
                "industry": item["industry"],
                "technologies": item["technologies"],
                "outcome": item["outcome"],
                "approval_tier": item["approval_tier"],
                "team_scope": item["team_scope"],
                "allowed_sections": item["allowed_sections"],
                "source_file": item["source_file"],
            }
        )

    manifest = {
        "company": "TechNova Solutions (Synthetic Demonstration Company)",
        "notice": "SYNTHETIC DEMONSTRATION DATA ONLY — Fictionalized company and client names. Never represent as real Accenture documents or actual client engagements.",
        "approval_tiers": {
            "PUBLIC": "Approved for external proposal citations without additional clearance.",
            "INTERNAL": "Accessible to INTERNAL and RESTRICTED users; requires Practice Lead review.",
            "RESTRICTED": "Accessible ONLY to RESTRICTED users; requires Executive/Legal sign-off.",
        },
        "documents": manifest_docs,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return created_paths


if __name__ == "__main__":
    paths = generate_technova_library()
    print(f"Generated {len(paths)} TechNova Solutions KB documents in {KB_ROOT}")
