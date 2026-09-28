"""
Audit trail for the AI agent.

The agent never changes stock or request status itself. It can only read data
and write *proposals* and *outreach drafts*; a human admin accepts or dismisses
each one. Every model call and tool call is stored as an AgentStep.
"""

from django.conf import settings
from django.db import models


class AgentRun(models.Model):
    class Kind(models.TextChoices):
        COPILOT = "copilot", "Admin copilot"
        ASSISTANT = "assistant", "Donor/patient assistant"

    class State(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        STOPPED = "stopped", "Stopped at step limit"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    started_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agent_runs")
    goal = models.TextField()
    provider = models.CharField(max_length=20)
    model = models.CharField(max_length=60, blank=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.RUNNING)
    final_answer = models.TextField(blank=True)
    error = models.TextField(blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"Run #{self.pk} {self.kind} ({self.state})"


class AgentStep(models.Model):
    class Type(models.TextChoices):
        THOUGHT = "thought", "Model text"
        TOOL_CALL = "tool_call", "Tool call"
        TOOL_RESULT = "tool_result", "Tool result"
        ERROR = "error", "Error"

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="steps")
    index = models.PositiveSmallIntegerField()
    type = models.CharField(max_length=12, choices=Type.choices)
    tool_name = models.CharField(max_length=60, blank=True)
    content = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["run", "index"]
        constraints = [models.UniqueConstraint(fields=["run", "index"], name="unique_step_index_per_run")]


class Proposal(models.Model):
    """The agent's recommendation on one pending blood request, awaiting a human decision."""

    class Action(models.TextChoices):
        APPROVE = "approve", "Approve"
        REJECT = "reject", "Reject"

    class State(models.TextChoices):
        OPEN = "open", "Open"
        ACCEPTED = "accepted", "Accepted"
        DISMISSED = "dismissed", "Dismissed"
        STALE = "stale", "Stale (request already decided)"

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="proposals")
    blood_request = models.ForeignKey("bloodbank.BloodRequest", on_delete=models.CASCADE, related_name="proposals")
    action = models.CharField(max_length=10, choices=Action.choices)
    use_group = models.CharField(max_length=3, blank=True)
    priority = models.PositiveSmallIntegerField(help_text="1 = most urgent")
    rationale = models.TextField()
    state = models.CharField(max_length=10, choices=State.choices, default=State.OPEN)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["state", "priority", "-created_at"]


class OutreachDraft(models.Model):
    """A message to eligible donors drafted by the agent. Never sent automatically."""

    class State(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved by admin"
        DISCARDED = "discarded", "Discarded"

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="outreach_drafts")
    blood_group = models.CharField(max_length=3)
    donors = models.ManyToManyField("accounts.DonorProfile", related_name="outreach_drafts")
    message = models.TextField()
    state = models.CharField(max_length=10, choices=State.choices, default=State.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
