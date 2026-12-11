"""Return deadline calculation engine supporting calendar/business days, inclusive cutoffs, and timezones."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app


@dataclass(frozen=True)
class DeadlineResult:
    """Computed return window breakdown for a purchase or simulated policy."""

    purchase_date: date
    deadline_date: date
    deadline_end_at: datetime
    current_date: date
    timezone_name: str
    return_days: int
    day_type: str
    inclusive_deadline: bool
    refund_type: str
    days_remaining: int
    hours_remaining: int
    is_within_window: bool
    is_returnable: bool
    window_status: str  # eligible | expiring_soon | expired | non_returnable
    status_label: str
    countdown_label: str

    def to_dict(self) -> dict:
        data = asdict(self)
        data["purchase_date"] = self.purchase_date.isoformat()
        data["deadline_date"] = self.deadline_date.isoformat()
        data["deadline_end_at"] = self.deadline_end_at.isoformat()
        data["current_date"] = self.current_date.isoformat()
        return data


def get_zoneinfo(timezone_name: str | None) -> tuple[ZoneInfo, str]:
    """Return a valid ZoneInfo object and normalized timezone name."""
    candidate = (timezone_name or "UTC").strip()
    try:
        return ZoneInfo(candidate), candidate
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC"), "UTC"


def resolve_reference_now(timezone_name: str | None, as_of: date | datetime | None = None) -> datetime:
    """Resolve current or test reference timestamp in the seller policy's timezone."""
    tz, _ = get_zoneinfo(timezone_name)
    if as_of is None:
        return datetime.now(timezone.utc).astimezone(tz)
    if isinstance(as_of, datetime):
        if as_of.tzinfo is None:
            return as_of.replace(tzinfo=tz)
        return as_of.astimezone(tz)
    return datetime.combine(as_of, time(12, 0, 0), tzinfo=tz)


def add_business_days(
    start_date: date,
    business_days: int,
    holidays: set[date] | None = None,
) -> date:
    """Advance ``start_date`` by ``business_days`` weekdays (Mon-Fri), skipping holidays."""
    if business_days <= 0:
        return start_date
    holiday_set = holidays or set()
    cursor = start_date
    added = 0
    while added < business_days:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5 and cursor not in holiday_set:
            added += 1
    return cursor


def calculate_deadline_date(
    purchase_date: date,
    return_days: int,
    day_type: str = "calendar",
    holidays: set[date] | None = None,
) -> date:
    """Calculate the return cutoff date from purchase date and policy duration."""
    if return_days <= 0:
        return purchase_date
    normalized_type = (day_type or "calendar").strip().lower()
    if normalized_type == "business":
        return add_business_days(purchase_date, return_days, holidays=holidays)
    return purchase_date + timedelta(days=return_days)


def evaluate_deadline(
    purchase_date: date,
    return_days: int,
    day_type: str = "calendar",
    inclusive_deadline: bool = True,
    timezone_name: str = "Asia/Kolkata",
    refund_type: str = "original_payment",
    as_of: date | datetime | None = None,
    expiring_soon_days: int | None = None,
    holidays: set[date] | None = None,
) -> DeadlineResult:
    """Evaluate return deadline status, countdown, and inclusive/timezone rules."""
    tz, resolved_tz_name = get_zoneinfo(timezone_name)
    now_tz = resolve_reference_now(resolved_tz_name, as_of=as_of)
    current_date = now_tz.date()

    if expiring_soon_days is None:
        try:
            expiring_soon_days = int(current_app.config.get("EXPIRING_SOON_DAYS", 3))
        except RuntimeError:
            expiring_soon_days = 3

    normalized_day_type = "business" if (day_type or "").lower() == "business" else "calendar"
    is_returnable = return_days > 0 and refund_type != "non_returnable"
    deadline_date = calculate_deadline_date(
        purchase_date=purchase_date,
        return_days=max(0, return_days),
        day_type=normalized_day_type,
        holidays=holidays,
    )

    if inclusive_deadline:
        deadline_end_at = datetime.combine(deadline_date, time(23, 59, 59), tzinfo=tz)
        days_remaining = (deadline_date - current_date).days
        is_within_window = is_returnable and (current_date <= deadline_date)
    else:
        # Strict exclusive cutoff: must be returned BEFORE deadline_date begins (00:00:00).
        deadline_end_at = datetime.combine(deadline_date, time(0, 0, 0), tzinfo=tz)
        last_valid_day = deadline_date - timedelta(days=1)
        days_remaining = (last_valid_day - current_date).days
        is_within_window = is_returnable and (current_date < deadline_date)

    delta_seconds = int((deadline_end_at - now_tz).total_seconds())
    hours_remaining = max(0, delta_seconds // 3600)

    if not is_returnable:
        window_status = "non_returnable"
        status_label = "Non-returnable"
        countdown_label = "Final sale item"
    elif not is_within_window:
        window_status = "expired"
        status_label = "Expired"
        elapsed = abs(days_remaining)
        if elapsed == 0:
            countdown_label = "Cutoff reached today"
        elif elapsed == 1:
            countdown_label = "Expired 1 day ago"
        else:
            countdown_label = f"Expired {elapsed} days ago"
    elif days_remaining <= expiring_soon_days:
        window_status = "expiring_soon"
        status_label = "Expiring soon"
        if days_remaining == 0:
            countdown_label = f"Last day today ({hours_remaining}h left)"
        elif days_remaining == 1:
            countdown_label = "1 day left"
        else:
            countdown_label = f"{days_remaining} days left"
    else:
        window_status = "eligible"
        status_label = "Eligible"
        countdown_label = f"{days_remaining} days left"

    return DeadlineResult(
        purchase_date=purchase_date,
        deadline_date=deadline_date,
        deadline_end_at=deadline_end_at,
        current_date=current_date,
        timezone_name=resolved_tz_name,
        return_days=return_days,
        day_type=normalized_day_type,
        inclusive_deadline=inclusive_deadline,
        refund_type=refund_type,
        days_remaining=days_remaining,
        hours_remaining=hours_remaining,
        is_within_window=is_within_window,
        is_returnable=is_returnable,
        window_status=window_status,
        status_label=status_label,
        countdown_label=countdown_label,
    )


def evaluate_purchase_deadline(
    purchase,
    as_of: date | datetime | None = None,
    expiring_soon_days: int | None = None,
) -> DeadlineResult:
    """Evaluate a Purchase using ONLY its immutable policy snapshot."""
    return evaluate_deadline(
        purchase_date=purchase.purchase_date,
        return_days=purchase.snapshot_return_days,
        day_type=purchase.snapshot_day_type,
        inclusive_deadline=purchase.snapshot_inclusive_deadline,
        timezone_name=purchase.snapshot_timezone,
        refund_type=purchase.snapshot_refund_type,
        as_of=as_of,
        expiring_soon_days=expiring_soon_days,
    )



def classify_urgency_bucket(days_remaining: int, within_window: bool) -> str:
    """Map window status and days remaining to safe/soon/critical/expired urgency tiers."""
    if not within_window:
        return "expired"
    if days_remaining <= 1:
        return "critical"
    if days_remaining <= 3:
        return "soon"
    return "safe"



def compute_business_days_between(start_date: date, end_date: date) -> int:
    """Count weekday business days strictly after start_date up to end_date (0 if end <= start)."""
    if end_date <= start_date:
        return 0
    count = 0
    cursor = start_date
    while cursor < end_date:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            count += 1
    return count
