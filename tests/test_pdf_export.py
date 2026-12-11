"""ReportLab eligibility PDF packet generation verification tests."""
from models.purchase import Purchase
from services.eligibility_service import evaluate_eligibility
from services.invoice_service import build_eligibility_pdf


def test_build_eligibility_pdf_generates_valid_pdf_bytes(seeded_app):
    with seeded_app.app_context():
        purchase = Purchase.query.first()
        report = evaluate_eligibility(purchase)
        buf = build_eligibility_pdf(purchase, report)
        data = buf.getvalue()
        assert data.startswith(b"%PDF-")
        assert len(data) > 800



def test_build_eligibility_pdf_works_across_multiple_purchases(seeded_app):
    with seeded_app.app_context():
        for p in Purchase.query.limit(3).all():
            rep = evaluate_eligibility(p)
            raw = build_eligibility_pdf(p, rep).getvalue()
            assert raw.startswith(b"%PDF-")



def test_sanitize_pdf_text_escapes_xml_characters(seeded_app):
    from services.eligibility_service import evaluate_eligibility
    from services.invoice_service import build_eligibility_pdf, sanitize_pdf_text
    from models.purchase import Purchase

    assert sanitize_pdf_text("Tom & Jerry <Pro>") == "Tom &amp; Jerry &lt;Pro&gt;"
    with seeded_app.app_context():
        p = Purchase.query.first()
        p.snapshot_conditions = "Keep box & cable <intact> > 100%"
        rep = evaluate_eligibility(p)
        pdf = build_eligibility_pdf(p, rep).getvalue()
        assert pdf.startswith(b"%PDF-")



def test_sanitize_pdf_text_handles_none():
    from services.invoice_service import sanitize_pdf_text

    assert sanitize_pdf_text(None) == ""
