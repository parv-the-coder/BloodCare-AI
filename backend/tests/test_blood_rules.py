from datetime import date, timedelta

import pytest

from bloodbank.blood import BLOOD_GROUPS, can_receive, compatible_donor_groups, recipients_for, validate_group
from bloodbank.eligibility import check_donor


def test_universal_donor_and_recipient():
    assert all(can_receive(r, "O-") for r in BLOOD_GROUPS)
    assert all(can_receive("AB+", d) for d in BLOOD_GROUPS)
    assert compatible_donor_groups("O-") == ["O-"]


def test_exact_match_is_preferred_first():
    for g in BLOOD_GROUPS:
        assert compatible_donor_groups(g)[0] == g


def test_rh_negative_cannot_receive_rh_positive():
    for r in ["O-", "A-", "B-", "AB-"]:
        assert not any(can_receive(r, d) for d in ["O+", "A+", "B+", "AB+"])


def test_recipients_for_is_inverse_of_can_receive():
    for d in BLOOD_GROUPS:
        assert set(recipients_for(d)) == {r for r in BLOOD_GROUPS if can_receive(r, d)}


def test_unknown_group_rejected():
    with pytest.raises(ValueError):
        validate_group("C+")
    assert validate_group(" ab+ ") == "AB+"


@pytest.mark.django_db
def test_donation_interval(make_donor, settings):
    settings.DONATION_INTERVAL_DAYS = 90
    recent = make_donor("recent", last_donation_days=30)
    e = check_donor(recent)
    assert not e.eligible
    assert e.next_eligible_date == recent.last_donation_date + timedelta(days=90)
    assert check_donor(make_donor("old", last_donation_days=90)).eligible
    assert check_donor(make_donor("never", last_donation_days=None)).eligible


@pytest.mark.django_db
def test_age_limits(make_donor):
    assert not check_donor(make_donor("young", age=17)).eligible
    assert not check_donor(make_donor("senior", age=66)).eligible
    assert check_donor(make_donor("adult", age=18)).eligible
