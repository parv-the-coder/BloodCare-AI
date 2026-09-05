"""Donor eligibility rules. Pure logic over a donor profile, no database writes."""

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from django.conf import settings


@dataclass
class Eligibility:
    eligible: bool
    reasons: list[str] = field(default_factory=list)
    next_eligible_date: date | None = None

    def as_dict(self) -> dict:
        d = asdict(self)
        d["next_eligible_date"] = self.next_eligible_date.isoformat() if self.next_eligible_date else None
        return d


def check_donor(donor, today: date | None = None, has_pending_donation: bool | None = None) -> Eligibility:
    """Return whether this donor may donate today, and if not, why and when they can."""
    today = today or date.today()
    reasons: list[str] = []
    next_date: date | None = None

    age = donor.age
    if age < settings.DONOR_MIN_AGE:
        reasons.append(f"Donors must be at least {settings.DONOR_MIN_AGE} (currently {age}).")
    if age > settings.DONOR_MAX_AGE:
        reasons.append(f"Donors must be {settings.DONOR_MAX_AGE} or younger (currently {age}).")

    if donor.last_donation_date:
        gap = timedelta(days=settings.DONATION_INTERVAL_DAYS)
        earliest = donor.last_donation_date + gap
        if today < earliest:
            reasons.append(
                f"Last donation was on {donor.last_donation_date.isoformat()}; "
                f"{settings.DONATION_INTERVAL_DAYS} days must pass between donations."
            )
            next_date = earliest

    if has_pending_donation is None:
        has_pending_donation = donor.donations.filter(status="pending").exists()
    if has_pending_donation:
        reasons.append("A previous donation is still awaiting review.")

    return Eligibility(eligible=not reasons, reasons=reasons, next_eligible_date=next_date)
