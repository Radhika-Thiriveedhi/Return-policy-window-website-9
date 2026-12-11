# Return Policy Window & Snapshot Engine

- **Immutable Policy Snapshots**: Registering a purchase captures `snapshot_policy_title`, `snapshot_return_days`, `snapshot_day_type`, `snapshot_inclusive_deadline`, `snapshot_timezone`, `snapshot_refund_type`, condition flags, and `snapshot_restocking_fee_pct`. Future edits by a merchant bump policy `version` without rewriting existing purchases.
- **Deadline Arithmetic**: Supports `calendar` days, weekday-only `business` days (Mon–Fri), inclusive (`23:59:59`) vs strict (`00:00:00`) cutoffs, and IANA timezones with clean UTC fallback.
- **Five-Point Eligibility Audit**: Checks deadline window, non-returnable policy state, condition/packaging/tags rules (with damaged/defective override), purchase proof (`order_number` or invoice upload), and absence of duplicate active tickets.

## Urgency Buckets
- `critical`: Within window and `days_remaining <= 1`.
- `soon`: Within window and `days_remaining <= 3`.
- `safe`: Within window and `days_remaining > 3`.
- `expired`: Past cutoff date.
