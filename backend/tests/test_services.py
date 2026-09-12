import pytest
from django.db import IntegrityError, connection, transaction

from bloodbank import services
from bloodbank.models import BloodStock, Donation


def units(group):
    return BloodStock.objects.get(blood_group=group).units


@pytest.mark.django_db
def test_exact_stock_is_enough(patient, admin_user, stock, make_request):
    """Regression for the original app, which used `stock > units` and refused this."""
    stock(A_pos=2)
    req = make_request(patient, "A+", units=2)
    services.approve_request(req.pk, admin_user)
    assert units("A+") == 0


@pytest.mark.django_db
def test_insufficient_stock_changes_nothing(patient, admin_user, stock, make_request):
    stock(A_pos=1)
    req = make_request(patient, "A+", units=2)
    with pytest.raises(services.InsufficientStock):
        services.approve_request(req.pk, admin_user)
    req.refresh_from_db()
    assert req.status == "pending" and units("A+") == 1


@pytest.mark.django_db
def test_compatible_substitute_and_incompatible_group(patient, admin_user, stock, make_request):
    stock(O_neg=3, B_pos=10)
    req = make_request(patient, "A+", units=2)
    with pytest.raises(services.DomainError):
        services.approve_request(req.pk, admin_user, use_group="B+")
    services.approve_request(req.pk, admin_user, use_group="O-")
    req.refresh_from_db()
    assert req.fulfilled_with == "O-" and units("O-") == 1


@pytest.mark.django_db
def test_cannot_decide_twice(patient, admin_user, stock, make_request):
    stock(A_pos=5)
    req = make_request(patient, "A+", units=1)
    services.reject_request(req.pk, admin_user, "duplicate")
    with pytest.raises(services.DomainError):
        services.approve_request(req.pk, admin_user)
    assert units("A+") == 5


@pytest.mark.django_db
def test_approving_donation_adds_stock_and_sets_last_donation(make_donor, admin_user, stock):
    stock(B_neg=1)
    donor = make_donor("bneg", group="B-")
    d = Donation.objects.create(donor=donor, blood_group="B-", units=1)
    services.approve_donation(d.pk, admin_user)
    donor.refresh_from_db()
    assert units("B-") == 2 and donor.last_donation_date is not None


@pytest.mark.django_db
def test_ineligible_donor_donation_cannot_be_approved(make_donor, admin_user, stock):
    stock(O_pos=0)
    donor = make_donor("tooSoon", last_donation_days=10)
    d = Donation.objects.create(donor=donor, blood_group="O+", units=1)
    with pytest.raises(services.DomainError):
        services.approve_donation(d.pk, admin_user)
    assert units("O+") == 0


@pytest.mark.django_db
def test_database_constraint_blocks_negative_stock(stock):
    """Even a buggy code path that bypasses the service layer cannot make stock negative."""
    stock(A_pos=1)
    with pytest.raises(IntegrityError), transaction.atomic(), connection.cursor() as c:
        c.execute("UPDATE bloodbank_bloodstock SET units = -1 WHERE blood_group = %s", ["A+"])


@pytest.mark.django_db(transaction=True)
def test_concurrent_approvals_never_overdraw(patient, admin_user, stock, make_request):
    """Two admins approve different requests for the last units at the same time.

    Needs PostgreSQL: SQLite has no row locks. Run with DATABASE_URL pointing at Postgres.
    """
    if connection.vendor != "postgresql":
        pytest.skip("row-lock test requires PostgreSQL")
    import threading

    stock(A_pos=2)
    r1 = make_request(patient, "A+", units=2)
    r2 = make_request(patient, "A+", units=2)
    results, barrier = [], threading.Barrier(2)

    def approve(req_id):
        from django.db import connection as conn
        barrier.wait()
        try:
            services.approve_request(req_id, admin_user)
            results.append("ok")
        except services.InsufficientStock:
            results.append("insufficient")
        finally:
            conn.close()

    threads = [threading.Thread(target=approve, args=(r.pk,)) for r in (r1, r2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["insufficient", "ok"]
    assert units("A+") == 0
