from django.conf import settings
from django.db import models
from django.db.models import Q

from .blood import BLOOD_GROUP_CHOICES


class BloodStock(models.Model):
    """One row per blood group. Units are whole-blood bags."""

    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES, unique=True)
    units = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["blood_group"]
        constraints = [models.CheckConstraint(condition=Q(units__gte=0), name="stock_units_non_negative")]

    def __str__(self) -> str:
        return f"{self.blood_group}: {self.units}"


class Status(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class Decision(models.Model):
    """Audit fields shared by donations and requests: who decided, when, and why."""

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decision_note = models.CharField(max_length=300, blank=True)

    class Meta:
        abstract = True


class Donation(Decision):
    donor = models.ForeignKey("accounts.DonorProfile", on_delete=models.CASCADE, related_name="donations")
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    units = models.PositiveSmallIntegerField(default=1)
    health_notes = models.CharField(max_length=200, blank=True, help_text="Recent illness, medication, etc.")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.CheckConstraint(condition=Q(units__gte=1) & Q(units__lte=2), name="donation_units_1_to_2"),
        ]

    def __str__(self) -> str:
        return f"Donation #{self.pk} {self.blood_group} x{self.units} ({self.status})"


class BloodRequest(Decision):
    class Urgency(models.TextChoices):
        ROUTINE = "routine", "Routine"
        URGENT = "urgent", "Urgent"
        EMERGENCY = "emergency", "Emergency"

    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blood_requests")
    patient_name = models.CharField(max_length=60)
    patient_age = models.PositiveSmallIntegerField()
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    units = models.PositiveSmallIntegerField()
    urgency = models.CharField(max_length=10, choices=Urgency.choices, default=Urgency.ROUTINE)
    reason = models.CharField(max_length=500)
    # Group the stock was actually drawn from (may differ from blood_group, e.g. O- for an A+ patient).
    fulfilled_with = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [models.CheckConstraint(condition=Q(units__gte=1), name="request_units_positive")]

    def __str__(self) -> str:
        return f"Request #{self.pk} {self.blood_group} x{self.units} ({self.status})"
