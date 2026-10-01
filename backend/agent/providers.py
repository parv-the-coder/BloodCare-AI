"""
Model providers behind one small interface, so the agent loop does not care
which model is driving it.

  session = provider.start(system_prompt, tool_specs)
  turn = session.send_user(text)              # first turn
  turn = session.send_tool_results(results)   # after executing turn.tool_calls

ScriptedProvider is a deterministic policy that calls the very same tools on
the very same data, so the agent loop can be built and tested offline. A hosted
model plugs in behind the same interface.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, Generator

from django.conf import settings


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class Turn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class ProviderError(Exception):
    pass


# --------------------------------------------------------------------------
# Scripted (deterministic, offline)
# --------------------------------------------------------------------------

_ids = itertools.count(1)


def _call(name: str, **args) -> ToolCall:
    return ToolCall(id=f"scripted_{next(_ids)}", name=name, args=args)


Policy = Generator[list[ToolCall] | str, list[dict], None]

URGENCY_RANK = {"emergency": 1, "urgent": 2, "routine": 4}


def copilot_policy(goal: str) -> Policy:
    """Triage the queue the way a careful admin would, using only tool results.

    Independent tool calls are batched into one turn (parallel function calling),
    so a full triage takes about six model turns regardless of queue size.
    """
    stock, pending = (yield [_call("get_stock_levels"), _call("list_pending_requests", limit=20)])
    threshold = stock["low_stock_threshold"]
    stock_units = {s["blood_group"]: s["units"] for s in stock["stock"]}
    requests = sorted(
        pending["requests"],
        key=lambda r: (URGENCY_RANK.get(r["urgency_stated_by_requester"], 4), -r["waiting_hours"]),
    )

    groups = sorted({r["blood_group"] for r in requests})
    supplies = (yield [_call("get_compatible_supply", recipient_group=g) for g in groups]) if groups else []
    preference = {s["recipient_group"]: [o["blood_group"] for o in s["compatible_groups_in_preference_order"]]
                  for s in supplies}

    calls, lines = [], []
    for r in requests:
        priority = URGENCY_RANK.get(r["urgency_stated_by_requester"], 4)
        if r["waiting_hours"] > 48:
            priority = max(1, priority - 1)
        options = [g for g in preference.get(r["blood_group"], []) if stock_units.get(g, 0) >= r["units"]]
        if options:
            use = options[0]
            stock_units[use] -= r["units"]  # reserve, so later proposals do not double-count stock
            why = (f"{r['units']} unit(s) of {use} are available"
                   + ("" if use == r["blood_group"] else f" (compatible substitute for {r['blood_group']})")
                   + f"; stated urgency is {r['urgency_stated_by_requester']} and it has waited {r['waiting_hours']} h.")
            calls.append(_call("propose_request_decision", request_id=r["request_id"], action="approve",
                               priority=priority, rationale=why, use_group=use))
            lines.append(f"#{r['request_id']}: approve with {use} (priority {priority})")
        else:
            why = (f"No compatible group has {r['units']} unit(s) left after higher-priority requests; "
                   f"recommend rejecting for now and contacting donors of {r['blood_group']}.")
            calls.append(_call("propose_request_decision", request_id=r["request_id"], action="reject",
                               priority=priority, rationale=why))
            lines.append(f"#{r['request_id']}: cannot be met from stock")
    if calls:
        yield calls

    low = [g for g, u in stock_units.items() if u < threshold][:4]
    found = (yield [_call("find_eligible_donors", blood_group=g, limit=10) for g in low]) if low else []
    drafts, drafted = [], []
    for g, f in zip(low, found):
        ids = [d["donor_id"] for d in f.get("eligible_donors", [])]
        if ids:
            msg = (f"Hello! BloodCare is running low on {g} blood. You are eligible to donate again, and one "
                   f"donation can help up to three patients. Could you visit the blood bank this week? Thank you.")
            drafts.append(_call("draft_donor_outreach", blood_group=g, donor_ids=ids, message=msg))
            drafted.append(f"{g} ({len(ids)} donor{'s' if len(ids) != 1 else ''})")
    if drafts:
        yield drafts

    summary = [f"Reviewed {len(requests)} pending request(s), most urgent first."] + lines
    summary.append(f"Groups below {threshold} units after these proposals: {', '.join(low) or 'none'}.")
    summary.append(f"Drafted outreach for {', '.join(drafted)}." if drafted else "No eligible donors found to contact.")
    summary.append("Nothing has been approved yet: review each proposal and accept or dismiss it.")
    yield "\n".join(summary)


class ScriptedSession:
    def __init__(self, policy: Policy):
        self.policy = policy
        self.started = False

    def _advance(self, value) -> Turn:
        try:
            out = next(self.policy) if not self.started else self.policy.send(value)
        except StopIteration:
            return Turn(text="Done.")
        self.started = True
        if isinstance(out, str):
            return Turn(text=out)
        return Turn(tool_calls=out)

    def send_user(self, text: str) -> Turn:
        return self._advance(None)

    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> Turn:
        return self._advance([r for _, r in results])


class ScriptedProvider:
    name = "scripted"
    model = "rule-based-policy-v1"

    def start(self, system: str, tool_specs: list[dict], kind: str, goal: str = "") -> ScriptedSession:
        policy = copilot_policy(goal)
        return ScriptedSession(policy)


def get_provider():
    if settings.AI_PROVIDER != "scripted":
        raise ProviderError(f"Unknown AI_PROVIDER {settings.AI_PROVIDER!r}.")
    return ScriptedProvider()
