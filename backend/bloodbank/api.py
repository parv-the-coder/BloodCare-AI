from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api import HasRole, IsBankAdmin
from accounts.models import DonorProfile, PatientProfile, User

from . import services
from .blood import BLOOD_GROUPS
from .eligibility import check_donor
from .models import BloodRequest, BloodStock, Donation, Status


def domain_error_response(e: Exception) -> Response:
    code = status.HTTP_409_CONFLICT if isinstance(e, services.InsufficientStock) else status.HTTP_400_BAD_REQUEST
    return Response({"detail": str(e)}, status=code)


# ---------------------------------------------------------------- serializers

class DonationSerializer(serializers.ModelSerializer):
    donor_name = serializers.CharField(source="donor.name", read_only=True)
    donor_age = serializers.IntegerField(source="donor.age", read_only=True)

    class Meta:
        model = Donation
        fields = ["id", "donor_name", "donor_age", "blood_group", "units", "health_notes", "status",
                  "created_at", "decided_at", "decision_note"]
        read_only_fields = ["blood_group", "status", "decided_at", "decision_note"]


class BloodRequestSerializer(serializers.ModelSerializer):
    requested_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BloodRequest
        fields = ["id", "requested_by_name", "patient_name", "patient_age", "blood_group", "units", "urgency",
                  "reason", "status", "fulfilled_with", "created_at", "decided_at", "decision_note"]
        read_only_fields = ["status", "fulfilled_with", "decided_at", "decision_note"]
        extra_kwargs = {"units": {"min_value": 1, "max_value": 10}, "patient_age": {"max_value": 120}}

    def get_requested_by_name(self, obj):
        return obj.requested_by.get_full_name() or obj.requested_by.username


class DecisionSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)
    use_group = serializers.ChoiceField(choices=BLOOD_GROUPS, required=False)


# ---------------------------------------------------------------- stock

class StockView(APIView):
    def get(self, request):
        existing = dict(BloodStock.objects.values_list("blood_group", "units"))
        return Response([
            {"blood_group": g, "units": existing.get(g, 0), "low": existing.get(g, 0) < settings.LOW_STOCK_THRESHOLD}
            for g in BLOOD_GROUPS
        ])


class StockAdjustView(APIView):
    """Manual correction by an admin (e.g. after a physical count or expired bags)."""

    permission_classes = [IsBankAdmin]

    def put(self, request, group):
        if group not in BLOOD_GROUPS:
            return Response({"detail": "Unknown blood group."}, status=400)
        try:
            units = int(request.data.get("units"))
        except (TypeError, ValueError):
            return Response({"detail": "units must be an integer."}, status=400)
        if not 0 <= units <= 10000:
            return Response({"detail": "units must be between 0 and 10000."}, status=400)
        with transaction.atomic():
            stock, _ = BloodStock.objects.select_for_update().get_or_create(blood_group=group)
            stock.units = units
            stock.save()
        return Response({"blood_group": group, "units": units})


# ---------------------------------------------------------------- donations

class DonationListView(APIView):
    permission_classes = [HasRole.of("donor", "admin") | IsBankAdmin]

    def get(self, request):
        qs = Donation.objects.select_related("donor__user")
        if not request.user.is_bank_admin:
            qs = qs.filter(donor__user=request.user)
        if st := request.query_params.get("status"):
            qs = qs.filter(status=st)
        return Response(DonationSerializer(qs[:200], many=True).data)

    def post(self, request):
        if request.user.role != User.Role.DONOR:
            return Response({"detail": "Only donors can submit donations."}, status=403)
        donor = get_object_or_404(DonorProfile, user=request.user)
        elig = check_donor(donor)
        if not elig.eligible:
            return Response({"detail": " ".join(elig.reasons), "eligibility": elig.as_dict()}, status=400)
        s = DonationSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(donor=donor, blood_group=donor.blood_group)
        return Response(s.data, status=201)


@api_view(["POST"])
@permission_classes([IsBankAdmin])
def decide_donation(request, pk, action):
    s = DecisionSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    note = s.validated_data.get("note", "")
    try:
        if action == "approve":
            d = services.approve_donation(pk, request.user, note)
        else:
            d = services.reject_donation(pk, request.user, note)
    except Donation.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)
    except services.DomainError as e:
        return domain_error_response(e)
    return Response(DonationSerializer(d).data)


# ---------------------------------------------------------------- requests

class RequestListView(APIView):
    def get(self, request):
        qs = BloodRequest.objects.select_related("requested_by")
        if not request.user.is_bank_admin:
            qs = qs.filter(requested_by=request.user)
        if st := request.query_params.get("status"):
            qs = qs.filter(status=st)
        return Response(BloodRequestSerializer(qs[:200], many=True).data)

    def post(self, request):
        if request.user.role not in (User.Role.DONOR, User.Role.PATIENT):
            return Response({"detail": "Only donors and patients can request blood."}, status=403)
        s = BloodRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(requested_by=request.user)
        return Response(s.data, status=201)


@api_view(["POST"])
@permission_classes([IsBankAdmin])
def decide_request(request, pk, action):
    s = DecisionSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    note = s.validated_data.get("note", "")
    try:
        if action == "approve":
            r = services.approve_request(pk, request.user, s.validated_data.get("use_group"), note)
        else:
            r = services.reject_request(pk, request.user, note)
    except BloodRequest.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)
    except services.DomainError as e:
        return domain_error_response(e)
    return Response(BloodRequestSerializer(r).data)


# ---------------------------------------------------------------- admin views

@api_view(["GET"])
@permission_classes([IsBankAdmin])
def dashboard(request):
    reqs = BloodRequest.objects.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status=Status.PENDING)),
        approved=Count("id", filter=Q(status=Status.APPROVED)),
        emergencies=Count("id", filter=Q(status=Status.PENDING, urgency=BloodRequest.Urgency.EMERGENCY)),
    )
    return Response({
        "donors": DonorProfile.objects.count(),
        "patients": PatientProfile.objects.count(),
        "units_in_stock": BloodStock.objects.aggregate(t=Sum("units"))["t"] or 0,
        "requests": reqs,
        "pending_donations": Donation.objects.filter(status=Status.PENDING).count(),
    })


@api_view(["GET"])
@permission_classes([IsBankAdmin])
def people(request, kind):
    model = DonorProfile if kind == "donors" else PatientProfile
    rows = []
    for p in model.objects.select_related("user").order_by("user__first_name")[:500]:
        row = {"id": p.pk, "name": p.name, "blood_group": p.blood_group, "age": p.age, "city": p.city,
               "mobile": p.mobile}
        if model is DonorProfile:
            row["last_donation_date"] = p.last_donation_date
            row["eligible"] = check_donor(p).eligible
        else:
            row["condition"] = p.condition
        rows.append(row)
    return Response(rows)
