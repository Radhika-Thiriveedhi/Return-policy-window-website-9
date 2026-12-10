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
