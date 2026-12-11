# ReturnWindow — Post-Purchase Return Policy & Deadline Tracker

ReturnWindow tracks retail purchases against seller-specific return policies by capturing immutable policy snapshots at registration time, computing timezone-aware calendar/business-day cutoffs, generating five-point eligibility audits, exporting ReportLab PDF packets, and managing customer-to-merchant return tickets.

## Highlights
- **Role Workspaces**: Customer tracker, Shop Owner catalog/policy/moderation console, and Admin governance portal.
- **Immutable Policy Snapshots**: Seller edits after purchase never mutate previously recorded customer deadlines.
- **Security Hardened**: HTTP security headers, strict local redirect checks, DOM XSS-free JS, traversal-safe uploads, formula-safe CSV exports, and XML-escaped PDFs.
- **Structured JSON APIs & Exports**: Health checks, deadline simulator, role metrics, and PDF/CSV reports.

## Quick Start

```bash
pip install -r requirements.txt
python app.py
```

## Verification & Quality Gates

```bash
python scripts/check_quality.py
python scripts/verify_platform.py
pytest -v
```

## Default Seeded Accounts (Local Development)
- Admin: `admin@returnwindow.app` / `Admin@123`
- Shop Owner: `owner@soundcraft.shop` / `ShopOwner@123`
- Customer: `ananya.sharma@example.com` / `Customer@123`

- Zero multi-line code or HTML duplication enforced via modular mixins and Jinja2 macros.
