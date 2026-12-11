# Changelog

## v1.2.0 — Security, Deduplication & Telemetry Release
- Added `Permissions-Policy` and `Cross-Origin-Opener-Policy` response headers and hardened `is_safe_redirect_url`.
- Removed DOM XSS `.innerHTML` sinks from `static/js/purchase.js` and added traversal checks to `/uploads/`.
- Neutralized spreadsheet formula triggers in `/admin/reports/export.csv` and escaped XML markup in PDF packets.
- Extracted `TimestampMixin`/`ActiveFlagMixin`, shop policy payload builders, and Jinja macros for zero code/HTML duplication.
- Expanded JSON telemetry endpoints across all blueprints and added comprehensive pytest regression coverage.

- Verified complete Phase 2 regression suite, CI workflows, and quality scripts.
