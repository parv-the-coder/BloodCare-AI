import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("DJANGO_DEBUG", "1")


@pytest.fixture(autouse=True)
def _never_call_a_real_model(settings):
    """Tests must never reach a real LLM, even when a developer's .env holds a key.

    (Setting os.environ here is too late: pytest-django loads settings before this file.)
    """
    settings.AI_PROVIDER = "scripted"
    settings.GEMINI_API_KEY = ""


@pytest.fixture
def make_donor(db):
    from accounts.models import DonorProfile, User

    def _make(username="donor1", group="O+", age=30, last_donation_days=None, city="Hyderabad"):
        today = date.today()
        u = User.objects.create_user(username, password="x-strong-pass-9", first_name=username.title(), role="donor")
        return DonorProfile.objects.create(
            user=u, blood_group=group, date_of_birth=today.replace(year=today.year - age) - timedelta(days=5),
            mobile="9999999999", city=city,
            last_donation_date=today - timedelta(days=last_donation_days) if last_donation_days is not None else None,
        )
    return _make


@pytest.fixture
def patient(db):
    from accounts.models import PatientProfile, User

    u = User.objects.create_user("pat", password="x-strong-pass-9", first_name="Pat", role="patient")
    PatientProfile.objects.create(user=u, blood_group="A+", date_of_birth=date(1990, 1, 1), mobile="9999999998")
    return u


@pytest.fixture
def admin_user(db):
    from accounts.models import User

    return User.objects.create_user("boss", password="x-strong-pass-9", role="admin", is_staff=True)


@pytest.fixture
def stock(db):
    from bloodbank.models import BloodStock

    def _set(**units):
        for group, n in units.items():
            g = group.replace("_neg", "-").replace("_pos", "+")
            BloodStock.objects.update_or_create(blood_group=g, defaults={"units": n})
    return _set


@pytest.fixture
def make_request(db):
    from bloodbank.models import BloodRequest

    def _make(user, group="A+", units=2, urgency="routine", reason="Planned surgery.", age=40):
        return BloodRequest.objects.create(requested_by=user, patient_name="P", patient_age=age, blood_group=group,
                                           units=units, urgency=urgency, reason=reason)
    return _make


@pytest.fixture
def client_for():
    from rest_framework.test import APIClient

    def _c(user=None):
        c = APIClient()
        if user:
            c.force_authenticate(user)
        return c
    return _c
