"""Upload extension filtering, cleanup helpers, and path traversal protections."""
import io
from pathlib import Path
from werkzeug.datastructures import FileStorage

from services.invoice_service import remove_uploaded_file, save_uploaded_file
from tests.conftest import login_as


def test_save_uploaded_file_blocks_executables_and_removes_safely(tmp_path):
    dest = tmp_path / "safe_invoices"
    dest.mkdir(parents=True, exist_ok=True)
    bad = FileStorage(stream=io.BytesIO(b"MZ"), filename="evil.exe")
    assert save_uploaded_file(bad, str(dest), {"pdf", "png"}) is None

    good = FileStorage(stream=io.BytesIO(b"%PDF-1.4"), filename="receipt.pdf")
    saved = save_uploaded_file(good, str(dest), {"pdf", "png"}, prefix="inv")
    assert saved is not None and (dest / saved).is_file()

    # Sibling escape attempt must not delete sibling files
    sibling = tmp_path / "safe_invoices_evil"
    sibling.mkdir(parents=True, exist_ok=True)
    secret = sibling / "keep.txt"
    secret.write_text("safe", encoding="utf-8")
    remove_uploaded_file(str(dest), "../safe_invoices_evil/keep.txt")
    assert secret.is_file()

    remove_uploaded_file(str(dest), saved)
    assert not (dest / saved).is_file()



def test_serve_upload_blocks_traversal_and_unknown_bucket(seeded_client):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    assert seeded_client.get("/uploads/invalid_bucket/file.pdf").status_code == 404
    assert seeded_client.get("/uploads/invoices/..%2fsecret.txt").status_code == 404
    assert seeded_client.get("/uploads/invoices/missing_receipt.pdf").status_code == 403
