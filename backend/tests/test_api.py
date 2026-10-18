import pytest

from bloodbank.models import BloodStock


@pytest.mark.django_db
def test_register_login_me(client_for):
    c = client_for()
    r = c.post("/api/auth/register", {
        "username": "newdonor", "password": "a-Long-pass-77", "first_name": "New", "role": "donor",
        "blood_group": "O+", "date_of_birth": "1995-05-05", "mobile": "9876543210",
    }, format="json")
    assert r.status_code == 201, r.content
    tok = c.post("/api/auth/token", {"username": "newdonor", "password": "a-Long-pass-77"}, format="json")
    assert tok.status_code == 200
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {tok.data['access']}")
    me = c.get("/api/auth/me").data
    assert me["role"] == "donor" and me["profile"]["eligibility"]["eligible"] is True


@pytest.mark.django_db
def test_cannot_self_register_as_admin(client_for):
    r = client_for().post("/api/auth/register", {
        "username": "sneaky", "password": "a-Long-pass-77", "first_name": "S", "role": "admin",
        "blood_group": "O+", "date_of_birth": "1995-05-05", "mobile": "9876543210",
    }, format="json")
    assert r.status_code == 400


@pytest.mark.django_db
def test_role_permissions(patient, admin_user, make_request, stock, client_for):
    stock(A_pos=5)
    req = make_request(patient, "A+", units=1)
    assert client_for(patient).post(f"/api/requests/{req.pk}/approve").status_code == 403
    assert client_for(patient).get("/api/dashboard").status_code == 403
    assert client_for(patient).post("/api/agent/runs").status_code == 403
    assert client_for().get("/api/stock").status_code == 401
    assert client_for(admin_user).post(f"/api/requests/{req.pk}/launch").status_code == 404
    r = client_for(admin_user).post(f"/api/requests/{req.pk}/approve", {"note": "ok"}, format="json")
    assert r.status_code == 200 and BloodStock.objects.get(blood_group="A+").units == 4


@pytest.mark.django_db
def test_users_only_see_their_own_requests(patient, make_donor, make_request, client_for):
    other = make_donor("other").user
    make_request(patient, "A+")
    make_request(other, "O+")
    data = client_for(patient).get("/api/requests").data
    assert len(data) == 1 and data[0]["blood_group"] == "A+"


@pytest.mark.django_db
def test_ineligible_donor_cannot_submit_donation(make_donor, client_for):
    donor = make_donor("recent", last_donation_days=5)
    r = client_for(donor.user).post("/api/donations", {"units": 1}, format="json")
    assert r.status_code == 400 and "days must pass" in r.data["detail"]


@pytest.mark.django_db
def test_insufficient_stock_is_409(patient, admin_user, make_request, stock, client_for):
    stock(A_pos=1)
    req = make_request(patient, "A+", units=3)
    assert client_for(admin_user).post(f"/api/requests/{req.pk}/approve").status_code == 409


@pytest.mark.django_db
def test_health(client_for):
    r = client_for().get("/api/health")
    assert r.status_code == 200 and r.data["ai_provider"] == "scripted"
