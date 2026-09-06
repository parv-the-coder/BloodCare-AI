from datetime import date

from django.contrib.auth.models import AbstractUser
from django.db import models

from bloodbank.blood import BLOOD_GROUP_CHOICES


class User(AbstractUser):
    """One user table with an explicit role, instead of the old design's
    'look up which profile table this user appears in' checks."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        DONOR = "donor", "Donor"
        PATIENT = "patient", "Patient"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.DONOR)

    @property
    def is_bank_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser


class Profile(models.Model):
    """Fields shared by donors and patients."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="%(class)s")
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUP_CHOICES)
    date_of_birth = models.DateField()
    mobile = models.CharField(max_length=15)
    city = models.CharField(max_length=60, blank=True)

    class Meta:
        abstract = True

    @property
    def age(self) -> int:
        today = date.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    @property
    def name(self) -> str:
        return self.user.get_full_name() or self.user.username


class DonorProfile(Profile):
    last_donation_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["blood_group"])]

    def __str__(self) -> str:
        return f"Donor {self.name} ({self.blood_group})"


class PatientProfile(Profile):
    condition = models.CharField(max_length=120, blank=True)
    doctor_name = models.CharField(max_length=60, blank=True)

    def __str__(self) -> str:
        return f"Patient {self.name} ({self.blood_group})"
