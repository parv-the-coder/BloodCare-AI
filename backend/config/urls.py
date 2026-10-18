from django.contrib import admin
from django.http import HttpResponse
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string
from django.urls import include, path, re_path
from rest_framework_simplejwt.views import TokenRefreshView

from accounts import api as accounts_api
from agent import api as agent_api
from bloodbank import api as bank_api


def spa(request):
    """Serve the React app's index.html for every non-API route (client-side routing)."""
    try:
        return HttpResponse(render_to_string("index.html", request=request))
    except TemplateDoesNotExist:
        return HttpResponse(
            "Frontend not built. Run `npm run build` in frontend/, or use the Vite dev server on :5173.",
            status=503, content_type="text/plain",
        )


api_patterns = [
    path("health", agent_api.health),
    # auth
    path("auth/register", accounts_api.RegisterView.as_view()),
    path("auth/token", accounts_api.LoginView.as_view()),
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
    # AI
    path("agent/runs", agent_api.CopilotRunView.as_view()),
    path("agent/runs/<int:pk>", agent_api.run_detail),
    path("agent/proposals", agent_api.proposals),
    re_path(r"^agent/proposals/(?P<pk>\d+)/(?P<decision>accept|dismiss)$", agent_api.review_proposal),
    path("agent/outreach", agent_api.outreach),
    re_path(r"^agent/outreach/(?P<pk>\d+)/(?P<decision>approve|discard)$", agent_api.review_outreach),
    path("assistant/chat", agent_api.AssistantView.as_view()),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include(api_patterns)),
    re_path(r"^(?!api/|django-admin/|static/).*$", spa),
]
