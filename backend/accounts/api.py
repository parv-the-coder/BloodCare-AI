from datetime import date

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from bloodbank.blood import BLOOD_GROUPS
from bloodbank.eligibility import check_donor

from .models import DonorProfile, PatientProfile, User


class IsBankAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_bank_admin)


class HasRole(permissions.BasePermission):
    """Use as HasRole.of("donor", "patient")."""

    roles: tuple[str, ...] = ()

    @classmethod
    def of(cls, *roles):
        return type(f"HasRole_{'_'.join(roles)}", (cls,), {"roles": roles})

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role in self.roles)


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=60)
    last_name = serializers.CharField(max_length=60, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=[User.Role.DONOR, User.Role.PATIENT])
    blood_group = serializers.ChoiceField(choices=BLOOD_GROUPS)
    date_of_birth = serializers.DateField()
    mobile = serializers.RegexField(r"^\+?\d{10,14}$", error_messages={"invalid": "Enter 10-14 digits."})
    city = serializers.CharField(max_length=60, required=False, allow_blank=True)
    condition = serializers.CharField(max_length=120, required=False, allow_blank=True)
    doctor_name = serializers.CharField(max_length=60, required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def validate_date_of_birth(self, value):
        if value >= date.today():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value

    def validate(self, data):
        validate_password(data["password"], User(username=data["username"], first_name=data["first_name"]))
        return data

    @transaction.atomic
    def create(self, data):
        profile_fields = {k: data.get(k, "") for k in ("blood_group", "mobile", "city")}
        profile_fields["date_of_birth"] = data["date_of_birth"]
        user = User.objects.create_user(
            username=data["username"], password=data["password"], first_name=data["first_name"],
            last_name=data.get("last_name", ""), email=data.get("email", ""), role=data["role"],
        )
        if user.role == User.Role.DONOR:
            DonorProfile.objects.create(user=user, **profile_fields)
        else:
            PatientProfile.objects.create(
                user=user, condition=data.get("condition", ""), doctor_name=data.get("doctor_name", ""), **profile_fields
            )
        return user


def profile_payload(user: User) -> dict | None:
    if user.role == User.Role.DONOR and hasattr(user, "donorprofile"):
        p = user.donorprofile
        return {
            "id": p.pk, "blood_group": p.blood_group, "age": p.age, "city": p.city, "mobile": p.mobile,
            "last_donation_date": p.last_donation_date,
            "eligibility": check_donor(p).as_dict(),
        }
    if user.role == User.Role.PATIENT and hasattr(user, "patientprofile"):
        p = user.patientprofile
        return {"id": p.pk, "blood_group": p.blood_group, "age": p.age, "city": p.city, "mobile": p.mobile,
                "condition": p.condition, "doctor_name": p.doctor_name}
    return None


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        return Response({"id": user.pk, "username": user.username, "role": user.role}, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    throttle_scope = "auth"


class MeView(APIView):
    def get(self, request):
        u = request.user
        role = User.Role.ADMIN if u.is_bank_admin else u.role
        return Response({
            "id": u.pk, "username": u.username, "first_name": u.first_name, "last_name": u.last_name,
            "role": role, "profile": profile_payload(u),
        })
