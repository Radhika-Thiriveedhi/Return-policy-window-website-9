# Merchant Storefront & Policy Management Guide

## Configuring Policies Without Breaking Buyer Trust
1. Create a clear storefront default policy at `/shop/policies/add` specifying calendar or business days, inclusive vs strict cutoffs, and refund resolution type.
2. Add SKU-specific overrides (`product_id`) for clearance or extended-warranty products.
3. Updating any policy automatically bumps its `version` while preserving existing customer purchase snapshots verbatim.
