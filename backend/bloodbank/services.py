"""Every state change to stock happens here, inside a transaction."""

from django.db import transaction
from django.utils import timezone

from .blood import can_receive, validate_group
from .eligibility import check_donor
from .models import BloodRequest, BloodStock, Donation, Status


class DomainError(Exception):
    """A business-rule violation, reported to the user as a 400/409."""


class InsufficientStock(DomainError):
    pass


def _get_stock(group: str) -> BloodStock:
    stock, _ = BloodStock.objects.get_or_create(blood_group=group)
    return stock


def _finish(obj, status: str, admin, note: str) -> None:
    obj.status = status
    obj.decided_by = admin
    obj.decided_at = timezone.now()
    obj.decision_note = (note or "")[:300]


@transaction.atomic
def approve_request(request_id: int, admin, use_group: str | None = None, note: str = "") -> BloodRequest:
    req = BloodRequest.objects.select_for_update().get(pk=request_id)
    if req.status != Status.PENDING:
        raise DomainError(f"Request #{req.pk} is already {req.status}.")

    group = validate_group(use_group or req.blood_group)
    if not can_receive(req.blood_group, group):
        raise DomainError(f"{group} blood is not compatible with a {req.blood_group} patient.")

    stock = _get_stock(group)
    if stock.units <= req.units:
        raise InsufficientStock(f"Only {stock.units} unit(s) of {group} in stock; request needs {req.units}.")

    stock.units -= req.units
    stock.save(update_fields=["units", "updated_at"])
    req.fulfilled_with = group
    _finish(req, Status.APPROVED, admin, note)
    req.save()
    return req


@transaction.atomic
def reject_request(request_id: int, admin, note: str = "") -> BloodRequest:
    req = BloodRequest.objects.select_for_update().get(pk=request_id)
    if req.status != Status.PENDING:
        raise DomainError(f"Request #{req.pk} is already {req.status}.")
    _finish(req, Status.REJECTED, admin, note)
    req.save()
    return req


@transaction.atomic
def approve_donation(donation_id: int, admin, note: str = "") -> Donation:
    donation = Donation.objects.select_for_update().select_related("donor").get(pk=donation_id)
    if donation.status != Status.PENDING:
        raise DomainError(f"Donation #{donation.pk} is already {donation.status}.")

    # Re-check at approval time: the donor may have had another donation approved meanwhile.
    elig = check_donor(donation.donor, has_pending_donation=False)
    if not elig.eligible:
        raise DomainError("Donor is not eligible: " + " ".join(elig.reasons))

    stock = _get_stock(donation.blood_group)
    stock.units += donation.units
    stock.save(update_fields=["units", "updated_at"])

    donation.donor.last_donation_date = timezone.localdate()
    donation.donor.save(update_fields=["last_donation_date"])
    _finish(donation, Status.APPROVED, admin, note)
    donation.save()
    return donation


@transaction.atomic
def reject_donation(donation_id: int, admin, note: str = "") -> Donation:
    donation = Donation.objects.select_for_update().get(pk=donation_id)
    if donation.status != Status.PENDING:
        raise DomainError(f"Donation #{donation.pk} is already {donation.status}.")
    _finish(donation, Status.REJECTED, admin, note)
    donation.save()
    return donation
