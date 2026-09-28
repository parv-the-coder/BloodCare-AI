from django.contrib import admin

from .models import AgentRun, AgentStep, OutreachDraft, Proposal


class StepInline(admin.TabularInline):
    model = AgentStep
    extra = 0
    readonly_fields = ("index", "type", "tool_name", "content")


@admin.register(AgentRun)
class RunAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "provider", "state", "started_by", "started_at")
    list_filter = ("kind", "state", "provider")
    inlines = [StepInline]


admin.site.register(Proposal)
admin.site.register(OutreachDraft)
