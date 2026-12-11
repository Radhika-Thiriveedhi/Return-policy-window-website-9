# Customer Return Protection & Claim Guide

## Registering Purchases & Preserving Receipts
1. Log purchases via `/customer/add-purchase` either from a verified storefront or by recording a custom external seller policy.
2. Upload an invoice (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`) or store your `order_number` so proof checks pass immediately.
3. Download official immutable PDF eligibility packets anytime from `/customer/purchase/<id>/summary.pdf`.
4. Submit return tickets while eligible via `/returns/request/<id>` and track seller decisions live.

## Customer JSON Endpoints
- `GET /customer/api/summary` — Window health breakdown (`eligible`, `expiring_soon`, `expired`, `active_tickets`).
- `GET /customer/api/digest` — Soonest-first list of open return deadlines.
- `GET /customer/api/protection-score` — Receipt & proof completeness readiness score (`0–100`).
- `GET /returns/api/ticket/<id>` — Single return claim detail JSON.

- Buyer digest, proof score, and ticket detail APIs verified via pytest.
- Complete buyer protection track tested end-to-end against seeded stores.
