# Security Hardening & Threat Mitigations

- **Response Headers (`app.py`)**: Enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), camera=(), microphone=()`, and `Cross-Origin-Opener-Policy: same-origin`.
- **Safe Redirect Validation (`utils/helpers.py`)**: Rejects external schemes, protocol-relative (`//host`), and backslash smuggling URLs on login redirects.
- **Upload Access & Traversal Containment (`routes/__init__.py`, `services/invoice_service.py`)**: Rejects path separators/`..` segments in `/uploads/<bucket>/<filename>`, enforces buyer/seller/admin ownership, and restricts deletion cleanly inside resolved target folders.
- **DOM XSS Mitigation (`static/js/purchase.js`)**: Zero `.innerHTML` usage; dynamic policy previews and option dropdowns are built with `document.createElement` and `textContent`.
- **CSV & PDF Sanitization**: `sanitize_csv_cell` neutralizes `=`, `+`, `-`, `@`, `\t`, `\r` formula prefixes in CSV exports; `sanitize_pdf_text` escapes XML entities for ReportLab `Paragraph`.
