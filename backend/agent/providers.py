"""
Model providers behind one small interface, so the agent loop does not care
which model is driving it.

  session = provider.start(system_prompt, tool_specs)
  turn = session.send_user(text)              # first turn
  turn = session.send_tool_results(results)   # after executing turn.tool_calls

GeminiProvider calls Google's Gemini API with function calling.
ScriptedProvider is a deterministic policy that calls the very same tools on
the very same data. It keeps the app usable (and the test suite free and
offline) when no API key is configured.
"""

from __future__ import annotations

import itertools
import logging
import re
import time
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
    finish_reason: str = ""

    @property
    def empty(self) -> bool:
        return not self.text and not self.tool_calls


class ProviderError(Exception):
    pass


log = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Gemini
# --------------------------------------------------------------------------

RETRYABLE_CODES = {429, 500, 502, 503, 504}
BACKOFF_SECONDS = (1.0, 2.5, 5.0)


class GeminiSession:
    def __init__(self, client, models: list[str] | str, system: str, tool_specs: list[dict],
                 retries: int = 2, sleep=time.sleep):
        from google.genai import types

        self.types = types
        self.client = client
        self.models = [models] if isinstance(models, str) else list(models)
        self.model = self.models[0]
        self.locked = False
        self.retries = retries
        self.sleep = sleep
        self.contents: list = []
        self.config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.2,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(
                    name=s["name"], description=s["description"], parameters_json_schema=s["parameters"]
                ) for s in tool_specs
            ])],
            # We run the tool loop ourselves so every call is validated and logged.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    def _call_model(self):
        """Call Gemini with retries on transient errors and fallback across models.

        Free-tier models regularly answer 503 ("high demand") or 429. Until a model
        has answered once, each model in the list is tried in turn; after that the
        session stays on that model, because its thought signatures are only valid
        for the model that produced them.
        """
        candidates = [self.model] if self.locked else self.models
        errors = []
        for model in candidates:
            for attempt in range(self.retries + 1):
                started = time.monotonic()
                try:
                    resp = self.client.models.generate_content(model=model, contents=self.contents, config=self.config)
                    log.info("gemini %s ok in %.1fs", model, time.monotonic() - started)
                    self.model, self.locked = model, True
                    return resp
                except Exception as e:  # noqa: BLE001 - classified below
                    code = getattr(e, "code", None)
                    log.warning("gemini %s failed in %.1fs: %s", model, time.monotonic() - started, code or type(e).__name__)
                    errors.append(f"{model}: {code or type(e).__name__}")
                    if code in RETRYABLE_CODES or code is None:
                        if attempt < self.retries:
                            self.sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)])
                            continue
                        break  # retries exhausted: try the next model
                    if code == 404 and not self.locked:
                        break  # model not available to this key: try the next one
                    raise ProviderError(f"Gemini request failed ({model}): {e}") from e
        raise ProviderError("Gemini is unavailable right now (" + "; ".join(errors[-4:]) + "). Try again shortly.")

    def _generate(self) -> Turn:
        resp = self._call_model()

        if not resp.candidates or resp.candidates[0].content is None:
            reason = getattr(resp, "prompt_feedback", None)
            raise ProviderError(f"Gemini returned no content (feedback: {reason}).")

        # Append the model's own Content object unchanged: newer Gemini models attach
        # thought signatures to function-call parts that must be sent back as-is.
        # An empty reply is not added: a model turn with no parts breaks the next request.
        content = resp.candidates[0].content
        if content.parts:
            self.contents.append(content)

        turn = Turn()
        reason = resp.candidates[0].finish_reason
        turn.finish_reason = getattr(reason, "name", str(reason or ""))
        texts = []
        for i, part in enumerate(content.parts or []):
            if part.function_call:
                fc = part.function_call
                turn.tool_calls.append(ToolCall(id=fc.id or f"call_{len(self.contents)}_{i}",
                                                name=fc.name, args=dict(fc.args or {})))
            elif part.text and not getattr(part, "thought", False):
                texts.append(part.text)
        turn.text = "\n".join(texts).strip()

        usage = resp.usage_metadata
        if usage:
            turn.input_tokens = usage.prompt_token_count or 0
            turn.output_tokens = (usage.candidates_token_count or 0) + (getattr(usage, "thoughts_token_count", 0) or 0)
        return turn

    def send_user(self, text: str) -> Turn:
        self.contents.append(self.types.Content(role="user", parts=[self.types.Part(text=text)]))
        return self._generate()

    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> Turn:
        parts = [
            self.types.Part(function_response=self.types.FunctionResponse(
                id=call.id if not call.id.startswith("call_") else None, name=call.name, response=result,
            ))
            for call, result in results
        ]
        self.contents.append(self.types.Content(role="user", parts=parts))
        return self._generate()


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, models: list[str], timeout_s: int = 40):
        from google import genai
        from google.genai import types

        self.models = models
        self.model = models[0]
        # A hard per-request timeout: a hung call is retried or falls back to the next
        # model instead of holding the web worker until Gunicorn kills it.
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_s * 1000))

    def start(self, system: str, tool_specs: list[dict], kind: str, goal: str = "") -> GeminiSession:
        return GeminiSession(self.client, self.models, system, tool_specs)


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


def assistant_policy(goal: str) -> Policy:
    """Answer common donor/patient questions with keyword routing over the read-only tools."""
    q = goal.lower()
    (me,) = (yield [_call("get_my_profile")])
    group = me.get("blood_group")
    if not group:
        yield "I couldn't find a donor or patient profile on your account."
        return

    if re.search(r"eligib|can i donate|when can i|next donation", q):
        (e,) = (yield [_call("check_my_eligibility")])
        if "error" in e:
            yield e["error"]
        elif e["eligible"]:
            yield f"Yes, you can donate today{', ' + me['first_name'] if me['first_name'] else ''}. Thank you for helping!"
        else:
            nxt = f" You can donate again from {e['next_eligible_date']}." if e["next_eligible_date"] else ""
            yield "You can't donate just yet: " + " ".join(e["reasons"]) + nxt
    elif re.search(r"availab|stock|in stock|is there", q):
        (a,) = (yield [_call("get_availability", blood_group=group)])
        parts = [f"{s['blood_group']}: {s['level']}" for s in a["compatible_supply"]]
        yield f"Blood you can receive as {group}: " + ", ".join(parts) + "."
    elif re.search(r"status|my request|my donation|history", q):
        (act,) = (yield [_call("list_my_activity")])
        reqs = act.get("requests", [])
        dons = act.get("donations", [])
        bits = [f"request #{r['request_id']} is {r['status']}" for r in reqs[:3]]
        bits += [f"donation #{d['donation_id']} is {d['status']}" for d in dons[:3]]
        yield ("Your latest activity: " + "; ".join(bits) + ".") if bits else "You have no requests or donations yet."
    else:
        (c,) = (yield [_call("get_compatibility", blood_group=group)])
        yield (f"As {group}, you can receive from {', '.join(c['can_receive_from'])} "
               f"and donate to {', '.join(c['can_donate_to'])}.")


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
        policy = copilot_policy(goal) if kind == "copilot" else assistant_policy(goal)
        return ScriptedSession(policy)


def get_provider():
    choice = settings.AI_PROVIDER
    if choice == "scripted" or (choice == "auto" and not settings.GEMINI_API_KEY):
        return ScriptedProvider()
    if not settings.GEMINI_API_KEY:
        raise ProviderError("AI_PROVIDER is 'gemini' but GEMINI_API_KEY is not set.")
    models = [settings.GEMINI_MODEL] + [m for m in settings.GEMINI_FALLBACK_MODELS if m != settings.GEMINI_MODEL]
    return GeminiProvider(settings.GEMINI_API_KEY, models, settings.GEMINI_TIMEOUT_SECONDS)
