"""Generate 5 synthetic sample RFPs (3 DOCX + 2 PDF) for evaluation."""

from __future__ import annotations

from pathlib import Path

from docx import Document as DocxDocument

SAMPLE_DIR = Path(__file__).resolve().parent / "sample_rfps"


def _write_minimal_pdf(path: Path, title: str, sections: list[tuple[str, list[str]]]) -> None:
    """Write a valid, text-extractable PDF file using pure Python (no extra deps)."""
    lines: list[str] = [title, "SYNTHETIC DEMONSTRATION RFP", ""]
    for heading, body_lines in sections:
        lines.append(heading)
        lines.extend(body_lines)
        lines.append("")

    # Split into pages (~40 lines per page)
    pages_lines = [lines[i : i + 38] for i in range(0, len(lines), 38)] or [[title]]

    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

    page_obj_nums: list[int] = []
    next_obj = 4
    content_objs: list[bytes] = []
    page_objs: list[bytes] = []

    for p_lines in pages_lines:
        page_num = next_obj
        content_num = next_obj + 1
        next_obj += 2
        page_obj_nums.append(page_num)

        stream_cmds = ["BT", "/F1 10 Tf", "50 750 Td", "14 TL"]
        for ln in p_lines:
            safe = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_cmds.append(f"({safe}) Tj T*")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")

        content_objs.append(
            f"{content_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        page_objs.append(
            f"{page_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_num} 0 R >>\nendobj\n".encode(
                "ascii"
            )
        )

    kids = " ".join(f"{n} 0 R" for n in page_obj_nums)
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_nums)} >>\nendobj\n".encode(
            "ascii"
        )
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )
    for po, co in zip(page_objs, content_objs):
        objects.append(po)
        objects.append(co)

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    path.write_bytes(bytes(pdf))


def _write_docx(path: Path, title: str, sections: list[tuple[str, list[str]]]) -> None:
    doc = DocxDocument()
    doc.add_heading(title, level=0)
    doc.add_paragraph("SYNTHETIC DEMONSTRATION RFP — For Evaluation Only")
    for heading, body_lines in sections:
        doc.add_heading(heading, level=1)
        for ln in body_lines:
            doc.add_paragraph(ln)
    doc.save(str(path))


def generate_all_sample_rfps(output_dir: Path | None = None) -> list[Path]:
    out = output_dir or SAMPLE_DIR
    out.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    p1 = out / "rfp_01_cloud_banking.docx"
    _write_docx(
        p1,
        "Horizon Trust Bank — Core Cloud & Zero-Trust Modernization RFP",
        [
            ("1. Executive Summary", [
                "Horizon Trust Bank seeks a systems integrator to migrate 35 core banking applications to a multi-region AWS/Azure landing zone.",
                "Proposers must summarize expected TCO reduction and zero-downtime migration strategy.",
            ]),
            ("2. Technical Architecture", [
                "Describe your Infrastructure-as-Code (Terraform/GitOps) landing zone design.",
                "Detail managed Kubernetes (EKS/AKS) containerization and OpenTelemetry observability.",
            ]),
            ("3. Security & Compliance", [
                "Confirm ISO/IEC 27001:2022 and SOC 2 Type II alignment.",
                "Describe Zero-Trust network segmentation and customer-managed encryption keys (CMEK).",
            ]),
            ("4. Delivery Methodology", [
                "Outline your SAFe Agile sprint cadence, migration pod structure, and cutover readiness gates.",
            ]),
        ],
    )
    created.append(p1)

    p2 = out / "rfp_02_data_ai_retail.docx"
    _write_docx(
        p2,
        "Vanguard Retail Group — Enterprise Lakehouse & GenAI Analytics RFP",
        [
            ("1. Executive Summary", [
                "Vanguard Retail Group wants to unify POS and e-commerce data into a Medallion Lakehouse with governed Generative AI demand forecasting.",
            ]),
            ("2. Technical Architecture", [
                "Specify Databricks Delta Lake or Snowflake Medallion pipelines and MLflow model tracking.",
                "Describe Responsible AI guardrails including citation verification and human-in-the-loop gates.",
            ]),
            ("3. Delivery Methodology", [
                "Propose a 90-day Wave 1 value-first delivery roadmap with joint Data Product teams.",
            ]),
            ("4. Team Credentials", [
                "Provide relevant retail or healthcare data lakehouse case studies with measurable outcomes.",
            ]),
        ],
    )
    created.append(p2)

    p3 = out / "rfp_03_erp_manufacturing.docx"
    _write_docx(
        p3,
        "Titan Industrial Corp — Global SAP S/4HANA Cloud Transformation RFP",
        [
            ("1. Executive Summary", [
                "Titan Industrial Corp is consolidating 5 regional ERPs into SAP S/4HANA Cloud across 10 manufacturing plants.",
            ]),
            ("2. Delivery Methodology", [
                "Explain your clean-core SAP Activate approach, SAP BTP side-by-side extensions, and mock cutover strategy.",
            ]),
            ("3. Team Credentials", [
                "Detail SAP-certified architect staffing and ITIL v4 30-day hypercare support.",
            ]),
            ("4. Pricing & Commercial", [
                "Provide binding regional rate cards and fixed-price penalty caps for 2027.",
            ]),
        ],
    )
    created.append(p3)

    p4 = out / "rfp_04_cyber_soc.pdf"
    _write_minimal_pdf(
        p4,
        "MetroGrid Energy — 24/7 Managed SOC & Zero-Trust RFP",
        [
            ("1. Executive Summary", [
                "MetroGrid Energy seeks a 24/7 Managed SOC and Zero-Trust identity partner across IT/OT environments.",
            ]),
            ("2. Technical Architecture", [
                "Describe SIEM/SOAR playbook automation and Okta conditional access integration.",
            ]),
            ("3. Security & Compliance", [
                "Confirm SOC 2 Type II and ISO 27001 controls and automated CVE scanning.",
            ]),
            ("4. Team Credentials", [
                "Provide relevant Zero-Trust/SOC case studies showing MTTR reduction and Tier-1 automation.",
            ]),
        ],
    )
    created.append(p4)

    p5 = out / "rfp_05_healthcare_gap_test.pdf"
    _write_minimal_pdf(
        p5,
        "SummitCare Health — Regulated Cloud & Clinical AI Portal RFP",
        [
            ("1. Executive Summary", [
                "SummitCare Health requires a HIPAA-aligned clinical data lakehouse and cloud portal.",
            ]),
            ("2. Security & Compliance", [
                "Confirm whether your practice holds FedRAMP High authorization and air-gapped classified hosting.",
                "Describe HIPAA PHI de-identification and audit logging.",
            ]),
            ("3. Pricing & Commercial", [
                "Provide binding SLA credit tiers and custom fixed-fee pricing for legacy data cleansing.",
            ]),
        ],
    )
    created.append(p5)

    return created


if __name__ == "__main__":
    files = generate_all_sample_rfps()
    for f in files:
        print(f"Generated: {f}")
