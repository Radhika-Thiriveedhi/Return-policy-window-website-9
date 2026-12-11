# Merchant Storefront & Policy Management Guide

## Configuring Policies Without Breaking Buyer Trust
1. Create a clear storefront default policy at `/shop/policies/add` specifying calendar or business days, inclusive vs strict cutoffs, and refund resolution type.
2. Add SKU-specific overrides (`product_id`) for clearance or extended-warranty products.
3. Updating any policy automatically bumps its `version` while preserving existing customer purchase snapshots verbatim.

## Storefront JSON Telemetry Endpoints
- `GET /shop/api/overview` — Storefront counts (products, active policies, pending tickets).
- `GET /shop/api/catalog` — Full product inventory and active/inactive breakdown.
- `GET /shop/api/policies` — Ordered policy registry with version metadata.
- `GET /shop/api/refund-metrics` — Approval rate percentage and total refunded payouts.

- Catalog, refund-metrics, and date guardrails verified with pytest.
- Verified across seeded seller catalogs (`SoundCraft`, `StrideGear`, `Oak&Pack`, `NordicHome`).
