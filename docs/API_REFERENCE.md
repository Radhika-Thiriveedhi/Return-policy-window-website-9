# ReturnWindow JSON & Export API Reference

## Public & Simulator Endpoints
- `GET /health` — Service health indicator.
- `GET /api/overview` — Verified shops, active policies, tracked purchases, and open claims.
- `GET /api/policies/public-stats` — Policy adoption statistics.
- `POST /api/simulate-deadline` — Interactive calendar/business-day deadline preview.

## Role-Scoped APIs
- `GET /customer/api/summary` — Customer window health metrics.
- `GET /customer/api/purchases` — Signed-in customer's tracked purchases and cutoffs.
- `GET /customer/api/notifications-count` — Unread/read notification summary.
- `GET /returns/api/my-tickets` — Customer return claim history.
- `GET /returns/api/eligibility-check/<purchase_id>` — Live five-point audit JSON.
- `GET /shop/api/overview` & `GET /shop/api/policies` & `GET /shop/api/requests-summary` — Merchant telemetry.
- `GET /admin/api/overview` & `GET /admin/api/shops` & `GET /admin/api/requests-breakdown` — Governance telemetry.
- `GET /admin/reports/export.csv` — Formula-sanitized CSV download.
