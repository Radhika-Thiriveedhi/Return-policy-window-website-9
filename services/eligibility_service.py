"""Return eligibility evaluation across deadline, policy, condition, proof, and prior claims."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime

from services.deadline_service import DeadlineResult, evaluate_purchase_deadline


@dataclass(frozen=True)
class EligibilityCheck:
    """Single rule evaluation item inside a purchase's eligibility audit."""

    key: str
    label: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class EligibilityReport:
    """Complete eligibility verdict and refund breakdown for a purchase."""

    purchase_id: int
    is_eligible: bool
    overall_status: str  # eligible | expiring_soon | action_needed | expired | non_returnable | return_submitted
    overall_label: str
    summary_headline: str
    deadline: DeadlineResult
    checks: list[EligibilityCheck]
    gross_amount: float
    restocking_fee_amount: float
    estimated_refund_amount: float
    active_request_status: str | None
    active_request_ticket: str | None

    def to_dict(self) -> dict:
        return {
            "purchase_id": self.purchase_id,
            "is_eligible": self.is_eligible,
            "overall_status": self.overall_status,
            "overall_label": self.overall_label,
            "summary_headline": self.summary_headline,
            "deadline": self.deadline.to_dict(),
            "checks": [asdict(c) for c in self.checks],
            "gross_amount": self.gross_amount,
            "restocking_fee_amount": self.restocking_fee_amount,
            "estimated_refund_amount": self.estimated_refund_amount,
            "active_request_status": self.active_request_status,
            "active_request_ticket": self.active_request_ticket,
        }


def _evaluate_condition_check(purchase) -> EligibilityCheck:
    is_damaged = bool(
        purchase.is_damaged_or_defective or purchase.item_condition == "damaged"
    )
    if is_damaged:
        return EligibilityCheck(
            key="condition",
            label="Product condition",
            passed=True,
            detail="Marked damaged or defective on arrival; eligible for inspection even if opened.",
        )

    failures: list[str] = []
    if purchase.snapshot_requires_unused:
        if purchase.item_condition == "used":
            failures.append("item is marked as used while seller requires unused condition")
        if not purchase.tags_intact and purchase.item_condition not in ("unopened",):
            failures.append("original tags are missing or removed")

    if purchase.snapshot_requires_original_packaging and not purchase.has_original_packaging:
        failures.append("original box/packaging is missing")

    if failures:
        return EligibilityCheck(
            key="condition",
            label="Product condition",
            passed=False,
            detail="Policy requirement unmet: " + "; ".join(failures) + ".",
        )

    return EligibilityCheck(
        key="condition",
        label="Product condition",
        passed=True,
        detail=f"Meets seller requirements ({purchase.condition_label}).",
    )


def _evaluate_proof_check(purchase) -> EligibilityCheck:
    has_invoice = bool(purchase.invoice_filename)
    has_order_ref = bool(purchase.order_number and purchase.order_number.strip())

    if not purchase.snapshot_requires_receipt:
        return EligibilityCheck(
            key="proof",
            label="Purchase proof",
            passed=True,
            detail="Receipt upload is optional under this seller's policy.",
        )

    if has_invoice:
        return EligibilityCheck(
            key="proof",
            label="Purchase proof",
            passed=True,
            detail="Invoice/receipt file attached and ready for seller review.",
        )

    if has_order_ref:
        return EligibilityCheck(
            key="proof",
            label="Purchase proof",
            passed=True,
            detail=f"Order reference {purchase.order_number} recorded (upload invoice PDF/photo for fastest approval).",
        )

    return EligibilityCheck(
        key="proof",
        label="Purchase proof",
        passed=False,
        detail="Seller requires purchase proof. Upload an invoice or enter your order number.",
    )


def evaluate_eligibility(
    purchase,
    as_of: date | datetime | None = None,
    expiring_soon_days: int | None = None,
) -> EligibilityReport:
    """Run all five return-eligibility checks against a purchase's locked snapshot."""
    deadline = evaluate_purchase_deadline(
        purchase,
        as_of=as_of,
        expiring_soon_days=expiring_soon_days,
    )

    policy_check = EligibilityCheck(
        key="policy",
        label="Seller policy allows returns",
        passed=deadline.is_returnable,
        detail=(
            f"{purchase.snapshot_return_days} {purchase.snapshot_day_type} days · "
            f"{purchase.snapshot_refund_type.replace('_', ' ').title()}"
            if deadline.is_returnable
            else "Purchased under a non-returnable / final-sale policy."
        ),
    )

    window_check = EligibilityCheck(
        key="window",
        label="Within return window",
        passed=deadline.is_within_window,
        detail=(
            f"Deadline {deadline.deadline_date.strftime('%b %d, %Y')} "
            f"({deadline.timezone_name}) — {deadline.countdown_label}."
        ),
    )

    condition_check = _evaluate_condition_check(purchase)
    proof_check = _evaluate_proof_check(purchase)

    active_req = purchase.active_return_request
    no_duplicate_check = EligibilityCheck(
        key="request_status",
        label="No duplicate return claim",
        passed=active_req is None,
        detail=(
            "No active return request yet."
            if active_req is None
            else f"Ticket {active_req.ticket_code} already submitted (status: {active_req.status.replace('_', ' ')})."
        ),
    )

    checks = [
        window_check,
        policy_check,
        condition_check,
        proof_check,
        no_duplicate_check,
    ]

    gross = purchase.total_amount
    if not deadline.is_returnable:
        fee = 0.0
        estimated_refund = 0.0
    else:
        fee_pct = max(0.0, float(purchase.snapshot_restocking_fee_pct or 0.0))
        fee = round(gross * (fee_pct / 100.0), 2)
        estimated_refund = round(max(0.0, gross - fee), 2)

    all_passed = all(c.passed for c in checks)

    if active_req is not None:
        overall_status = "return_submitted"
        overall_label = f"Return {active_req.status.replace('_', ' ').title()}"
        headline = f"Return request {active_req.ticket_code} is currently {active_req.status.replace('_', ' ')}."
    elif not deadline.is_returnable:
        overall_status = "non_returnable"
        overall_label = "Non-returnable"
        headline = "This item was purchased under a final-sale policy and cannot be returned."
    elif not deadline.is_within_window:
        overall_status = "expired"
        overall_label = "Expired"
        headline = f"The return window closed on {deadline.deadline_date.strftime('%b %d, %Y')} ({deadline.countdown_label})."
    elif not condition_check.passed or not proof_check.passed:
        overall_status = "action_needed"
        overall_label = "Requirements unmet"
        unmet = [c.label.lower() for c in (condition_check, proof_check) if not c.passed]
        headline = f"Still within return window ({deadline.countdown_label}), but {' and '.join(unmet)} need attention."
    elif deadline.window_status == "expiring_soon":
        overall_status = "expiring_soon"
        overall_label = "Expiring soon"
        headline = f"Eligible for return now — submit before {deadline.deadline_date.strftime('%b %d, %Y')} ({deadline.countdown_label})."
    else:
        overall_status = "eligible"
        overall_label = "Eligible"
        headline = f"Eligible for return until {deadline.deadline_date.strftime('%b %d, %Y')} ({deadline.countdown_label})."

    return EligibilityReport(
        purchase_id=purchase.id,
        is_eligible=all_passed,
        overall_status=overall_status,
        overall_label=overall_label,
        summary_headline=headline,
        deadline=deadline,
        checks=checks,
        gross_amount=gross,
        restocking_fee_amount=fee,
        estimated_refund_amount=estimated_refund,
        active_request_status=active_req.status if active_req else None,
        active_request_ticket=active_req.ticket_code if active_req else None,
    )



def summarize_purchase_windows(purchases: list, expiring_soon_days: int = 3) -> dict:
    """Compute eligible, expiring-soon, expired, and active-ticket counts for a list of purchases."""
    summary = {"total": len(purchases), "eligible": 0, "expiring_soon": 0, "expired": 0, "active_tickets": 0}
    for purchase in purchases:
        rep = evaluate_eligibility(purchase, expiring_soon_days=expiring_soon_days)
        if rep.is_eligible:
            summary["eligible"] += 1
        if rep.overall_status == "expiring_soon":
            summary["expiring_soon"] += 1
        if rep.overall_status == "expired":
            summary["expired"] += 1
        if rep.active_request_ticket:
            summary["active_tickets"] += 1
    return summary



def compute_refund_amount(gross_amount: float, restocking_fee_pct: float, is_returnable: bool = True) -> tuple[float, float]:
    """Return (fee_amount, estimated_refund_amount) rounded to 2 decimal places."""
    if not is_returnable or gross_amount <= 0:
        return 0.0, 0.0
    pct = max(0.0, min(100.0, float(restocking_fee_pct or 0.0)))
    fee = round(float(gross_amount) * (pct / 100.0), 2)
    return fee, round(max(0.0, float(gross_amount) - fee), 2)



def list_expiring_soon_purchases(purchases: list, expiring_soon_days: int = 3) -> list:
    """Return eligible purchases expiring within threshold ordered soonest-first."""
    matched = []
    for p in purchases:
        rep = evaluate_eligibility(p, expiring_soon_days=expiring_soon_days)
        if rep.overall_status == "expiring_soon" and rep.is_eligible:
            matched.append((rep.deadline.days_remaining, p))
    matched.sort(key=lambda item: item[0])
    return [item[1] for item in matched]



def get_shop_request_breakdown(shop_requests: list) -> dict[str, int]:
    """Aggregate merchant or platform return ticket counts across lifecycle states."""
    breakdown = {"pending": 0, "under_review": 0, "approved": 0, "rejected": 0, "refunded": 0, "cancelled": 0}
    for req in shop_requests:
        key = getattr(req, "status", "pending") or "pending"
        breakdown[key] = breakdown.get(key, 0) + 1
    return breakdown



def _pct_ratio(numerator: int, denominator: int) -> float:
    """Compute bounded 1-decimal percentage ratio safely for zero denominators."""
    return round((numerator / denominator) * 100.0, 1) if denominator > 0 else 0.0


def summarize_refund_payouts(requests_list: list) -> dict:
    """Aggregate merchant payout totals and approval rate percentage across return claims."""
    total = len(requests_list)
    approved = [r for r in requests_list if getattr(r, "status", "") in ("approved", "refunded")]
    total_refunded = round(sum(float(getattr(r, "refund_amount", 0.0) or 0.0) for r in approved), 2)
    rate = _pct_ratio(len(approved), total)
    return {"total_requests": total, "approved_or_refunded": len(approved), "total_payout": total_refunded, "approval_rate_pct": rate}



def compute_buyer_protection_score(purchases: list) -> dict:
    """Calculate 0-100 buyer receipt readiness score based on recorded proof completeness."""
    if not purchases:
        return {"purchases": 0, "with_proof": 0, "score": 0, "tier": "Starter"}
    with_proof = sum(1 for p in purchases if p.invoice_filename or (p.order_number and p.order_number.strip()))
    proof_pct = round((with_proof / len(purchases)) * 100.0, 1)
    tier = "Protected" if proof_pct >= 75.0 else "Standard"
    return {"purchases": len(purchases), "with_proof": with_proof, "score": int(proof_pct), "tier": tier}
