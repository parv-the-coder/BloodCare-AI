from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.api import HasRole, IsBankAdmin
from bloodbank import services
from bloodbank.models import Status

from .models import AgentRun, OutreachDraft, Proposal
from .providers import get_provider
from .runner import run_agent

DEFAULT_COPILOT_GOAL = "Triage all pending blood requests against current stock and prepare outreach for low-stock groups."


class StepSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    type = serializers.CharField()
    tool_name = serializers.CharField()
    content = serializers.JSONField()


class ProposalSerializer(serializers.ModelSerializer):
    request = serializers.SerializerMethodField()

    class Meta:
        model = Proposal
        fields = ["id", "run_id", "action", "use_group", "priority", "rationale", "state", "review_error",
                  "created_at", "request"]

    def get_request(self, p):
        r = p.blood_request
        return {"id": r.pk, "patient_name": r.patient_name, "blood_group": r.blood_group, "units": r.units,
                "urgency": r.urgency, "status": r.status}


class OutreachSerializer(serializers.ModelSerializer):
    recipients = serializers.SerializerMethodField()

    class Meta:
        model = OutreachDraft
        fields = ["id", "run_id", "blood_group", "message", "state", "created_at", "recipients"]

    def get_recipients(self, d):
        return [{"id": x.pk, "name": x.name, "city": x.city} for x in d.donors.select_related("user")]


def run_payload(run: AgentRun) -> dict:
    return {
        "id": run.pk, "kind": run.kind, "goal": run.goal, "provider": run.provider, "model": run.model,
        "state": run.state, "final_answer": run.final_answer, "error": run.error,
        "input_tokens": run.input_tokens, "output_tokens": run.output_tokens,
        "started_at": run.started_at, "finished_at": run.finished_at,
        "steps": StepSerializer(run.steps.all(), many=True).data,
        "proposals": ProposalSerializer(run.proposals.select_related("blood_request"), many=True).data,
        "outreach_drafts": OutreachSerializer(run.outreach_drafts.all(), many=True).data,
    }


class GoalSerializer(serializers.Serializer):
    goal = serializers.CharField(max_length=500, required=False, allow_blank=True)


class CopilotRunView(APIView):
    permission_classes = [IsBankAdmin]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "agent"

    def get(self, request):
        runs = AgentRun.objects.filter(kind=AgentRun.Kind.COPILOT)[:20]
        return Response([{"id": r.pk, "state": r.state, "provider": r.provider, "started_at": r.started_at,
                          "goal": r.goal} for r in runs])

    def post(self, request):
        s = GoalSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        goal = s.validated_data.get("goal") or DEFAULT_COPILOT_GOAL
        run = run_agent(AgentRun.Kind.COPILOT, request.user, goal)
        return Response(run_payload(run), status=201)


@api_view(["GET"])
@permission_classes([IsBankAdmin])
def run_detail(request, pk):
    run = AgentRun.objects.filter(pk=pk).first()
    if not run:
        return Response({"detail": "Not found."}, status=404)
    return Response(run_payload(run))


@api_view(["GET"])
@permission_classes([IsBankAdmin])
def proposals(request):
    qs = Proposal.objects.select_related("blood_request")
    qs = qs.filter(state=request.query_params.get("state", Proposal.State.OPEN))
    return Response(ProposalSerializer(qs[:100], many=True).data)


@api_view(["POST"])
@permission_classes([IsBankAdmin])
def review_proposal(request, pk, decision):
    with transaction.atomic():
        p = Proposal.objects.select_for_update().select_related("blood_request").filter(pk=pk).first()
        if not p:
            return Response({"detail": "Not found."}, status=404)
        if p.state != Proposal.State.OPEN:
            return Response({"detail": f"Proposal is already {p.state}."}, status=409)
        if p.blood_request.status != Status.PENDING:
            p.state = Proposal.State.STALE
            p.save(update_fields=["state"])
            return Response({"detail": "The request was already decided; proposal marked stale."}, status=409)

        if decision == "accept":
            note = f"Accepted AI proposal #{p.pk}: {p.rationale}"[:300]
            try:
                # The same transactional service a manual approval uses: the AI path gets no shortcut.
                if p.action == Proposal.Action.APPROVE:
                    services.approve_request(p.blood_request_id, request.user, p.use_group or None, note)
                else:
                    services.reject_request(p.blood_request_id, request.user, note)
            except services.DomainError as e:
                p.review_error = str(e)[:300]
                p.save(update_fields=["review_error"])
                return Response({"detail": str(e)}, status=409)
            p.state = Proposal.State.ACCEPTED
        else:
            p.state = Proposal.State.DISMISSED
        p.reviewed_by = request.user
        p.reviewed_at = timezone.now()
        p.save()
    return Response(ProposalSerializer(p).data)


@api_view(["GET"])
@permission_classes([IsBankAdmin])
def outreach(request):
    qs = OutreachDraft.objects.filter(state=request.query_params.get("state", OutreachDraft.State.DRAFT))
    return Response(OutreachSerializer(qs[:50], many=True).data)


@api_view(["POST"])
@permission_classes([IsBankAdmin])
def review_outreach(request, pk, decision):
    d = OutreachDraft.objects.filter(pk=pk, state=OutreachDraft.State.DRAFT).first()
    if not d:
        return Response({"detail": "Draft not found or already reviewed."}, status=404)
    d.state = OutreachDraft.State.APPROVED if decision == "approve" else OutreachDraft.State.DISCARDED
    if decision == "approve" and (msg := (request.data.get("message") or "").strip()):
        d.message = msg[:1000]  # admin may edit before approving
    d.save()
    return Response(OutreachSerializer(d).data)


class ChatSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=500)


class AssistantView(APIView):
    permission_classes = [HasRole.of("donor", "patient")]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "assistant"

    def post(self, request):
        s = ChatSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        run = run_agent(AgentRun.Kind.ASSISTANT, request.user, s.validated_data["message"])
        return Response({
            "run_id": run.pk, "state": run.state, "provider": run.provider,
            "answer": run.final_answer or run.error,
            "tools_used": list(run.steps.filter(type="tool_call").values_list("tool_name", flat=True)),
        }, status=201)


@api_view(["GET"])
@permission_classes([])
def health(request):
    """Liveness/readiness for Render: checks the database and reports which AI provider is active."""
    from django.db import connection

    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        db = "ok"
    except Exception as e:  # noqa: BLE001
        return Response({"status": "error", "database": str(e)}, status=503)
    try:
        provider = get_provider().name
    except Exception as e:  # noqa: BLE001
        provider = f"misconfigured: {e}"
    return Response({"status": "ok", "database": db, "ai_provider": provider})
