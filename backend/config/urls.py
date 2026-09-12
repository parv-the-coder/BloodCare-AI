from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts import api as accounts_api
from bloodbank import api as bank_api


api_patterns = [
    # auth
    path("auth/register", accounts_api.RegisterView.as_view()),
    path("auth/token", TokenObtainPairView.as_view()),
    path("auth/token/refresh", TokenRefreshView.as_view()),
    path("auth/me", accounts_api.MeView.as_view()),
    # blood bank
    path("stock", bank_api.StockView.as_view()),
    re_path(r"^stock/(?P<group>(?:AB|A|B|O)[+-])$", bank_api.StockAdjustView.as_view()),
    path("donations", bank_api.DonationListView.as_view()),
    re_path(r"^donations/(?P<pk>\d+)/(?P<action>approve|reject)$", bank_api.decide_donation),
    path("requests", bank_api.RequestListView.as_view()),
    re_path(r"^requests/(?P<pk>\d+)/(?P<action>approve|reject)$", bank_api.decide_request),
    path("dashboard", bank_api.dashboard),
    re_path(r"^people/(?P<kind>donors|patients)$", bank_api.people),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include(api_patterns)),
]
