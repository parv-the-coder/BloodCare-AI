from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DonorProfile, PatientProfile, User


@admin.register(User)
class BloodCareUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("BloodCare", {"fields": ("role",)}),)
    list_display = ("username", "first_name", "last_name", "role", "is_staff")
    list_filter = ("role", "is_staff")


@admin.register(DonorProfile)
class DonorAdmin(admin.ModelAdmin):
    list_display = ("user", "blood_group", "city", "last_donation_date")
    list_filter = ("blood_group",)


@admin.register(PatientProfile)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("user", "blood_group", "city", "condition")
    list_filter = ("blood_group",)
