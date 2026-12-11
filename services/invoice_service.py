"""Upload handling for invoices, product photos, evidence, and PDF eligibility packets."""

from __future__ import annotations

import uuid
from xml.sax.saxutils import escape as xml_escape
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from utils.helpers import format_money
from utils.validators import is_allowed_file


def save_uploaded_file(
    file_storage: FileStorage | None,
    destination_dir: str,
    allowed_extensions: set[str],
    prefix: str = "doc",
) -> str | None:
    """Validate and save an uploaded file with a unique sanitized filename."""
    if not file_storage or not file_storage.filename:
        return None

    original_name = secure_filename(file_storage.filename)
    if not original_name or not is_allowed_file(original_name, allowed_extensions):
        return None

    target_dir = Path(destination_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{prefix}_{uuid.uuid4().hex[:10]}_{original_name}"
    file_storage.save(str(target_dir / stored_name))
    return stored_name


def remove_uploaded_file(destination_dir: str, filename: str | None) -> None:
    """Delete an uploaded file safely if it exists inside ``destination_dir``."""
    if not filename:
        return
    base = Path(destination_dir).resolve()
    target = (base / filename).resolve()
    if target.parent == base and target.is_file():
        target.unlink()


def sanitize_pdf_text(text: str | None) -> str:
    """Escape XML special characters before passing strings to ReportLab Paragraph."""
    return xml_escape(str(text or ""))


def build_eligibility_pdf(purchase, report) -> BytesIO:
    """Build a crisp downloadable PDF Return Eligibility Summary packet."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"ReturnWindow Summary - {purchase.reference_code}",
    )

    styles = getSampleStyleSheet()
    forest = colors.HexColor("#1F4E3D")
    sand = colors.HexColor("#F4F0E8")
    ink = colors.HexColor("#1B1A17")
    muted = colors.HexColor("#58534A")

    title_style = ParagraphStyle(
        "RWTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=forest,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "RWSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=muted,
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "RWSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=ink,
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "RWBody",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=ink,
        leading=13,
    )

    story = [
        Paragraph("ReturnWindow · Return Eligibility Summary", title_style),
        Paragraph(
            sanitize_pdf_text(f"Reference {purchase.reference_code} · Generated from locked seller policy snapshot"),
            subtitle_style,
        ),
    ]

    overview_rows = [
        ["Product", purchase.product.product_name if purchase.product else "—"],
        ["Seller", purchase.shop.shop_name if purchase.shop else "—"],
        ["Order / Receipt #", purchase.order_number or "Not provided"],
        ["Purchase Date", purchase.purchase_date.strftime("%b %d, %Y")],
        [
            "Locked Policy",
            f"{purchase.snapshot_policy_title} ({purchase.snapshot_return_days} {purchase.snapshot_day_type} days)",
        ],
        [
            "Return Deadline",
            f"{report.deadline.deadline_date.strftime('%b %d, %Y')} ({report.deadline.timezone_name}) · "
            + ("Inclusive" if report.deadline.inclusive_deadline else "Strict cutoff"),
        ],
        ["Overall Verdict", f"{report.overall_label} — {report.summary_headline}"],
        [
            "Estimated Refund",
            f"{format_money(report.estimated_refund_amount, purchase.currency)} "
            f"(Gross {format_money(report.gross_amount, purchase.currency)}, "
            f"Fee {format_money(report.restocking_fee_amount, purchase.currency)})",
        ],
    ]

    overview_table = Table(overview_rows, colWidths=[1.7 * inch, 5.1 * inch])
    overview_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), sand),
                ("TEXTCOLOR", (0, 0), (-1, -1), ink),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCD4C6")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(overview_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph("Five-Point Eligibility Audit", section_style))

    check_rows = [["Check", "Status", "Details"]]
    for chk in report.checks:
        check_rows.append(
            [
                chk.label,
                "PASS" if chk.passed else "FAIL",
                Paragraph(sanitize_pdf_text(chk.detail), body_style),
            ]
        )

    check_table = Table(check_rows, colWidths=[1.8 * inch, 0.8 * inch, 4.2 * inch])
    check_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), forest),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCD4C6")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(check_table)

    if purchase.snapshot_conditions:
        story.append(Spacer(1, 10))
        story.append(Paragraph("Locked Seller Return Conditions", section_style))
        story.append(Paragraph(sanitize_pdf_text(purchase.snapshot_conditions), body_style))

    doc.build(story)
    buffer.seek(0)
    return buffer
