from django.contrib import admin

from .models import BloodRequest, BloodStock, Donation


@admin.register(BloodStock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("blood_group", "units", "updated_at")


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ("id", "donor", "blood_group", "units", "status", "created_at")
    list_filter = ("status", "blood_group")


@admin.register(BloodRequest)
class RequestAdmin(admin.ModelAdmin):
    list_display = ("id", "patient_name", "blood_group", "units", "urgency", "status", "created_at")
    list_filter = ("status", "urgency", "blood_group")
