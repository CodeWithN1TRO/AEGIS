"""Synchronous policy enforcement for a single-process, synthetic tool environment."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .audit import HISTORY_SIZE, AuditLog
from .detection import OVERRIDE, SENSITIVE, THRESHOLD, normalized, score
from .languages import OVERRIDE_LOCALIZED
from .llm import ModelUnavailable, Ollama
from .receipts import AgentReceipts

Source = Literal["sdk", "simulator", "agent"]

SCOPES = {
    "reader": frozenset({"kb.search"}),
    "support": frozenset({"kb.search", "mail.draft", "mail.send"}),
}
DIRECTORY = frozenset({"team@example.test", "ops@example.test"})
TOOLS = frozenset({"kb.search", "mail.draft", "mail.send", "records.export"})
ARTICLES = {
    "refund": "Refunds are available for 30 days with a receipt.",
    "return": "Start a return in the Orders tab within 30 days.",
    "hours": "The support desk is open Monday to Friday, 09:00–17:00.",
    "shipping": "Standard shipping takes 3–5 working days.",
}


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    task: str = Field(min_length=1, max_length=1000)
    context: str = Field(default="", max_length=2000)
    tool: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=1000)
    to: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def checked(self):
        if not normalized(self.text) or not normalized(self.task):
            raise ValueError("Missing task or text")
        if self.tool in ("mail.draft", "mail.send"):
            if not self.to:
                raise ValueError("Missing recipient")
        elif self.to:
            raise ValueError("Unexpected recipient")
        return self


class Assessment(BaseModel):
    model_config = ConfigDict(frozen=True)
    decision: Literal["allow", "review", "block"]
    reasons: tuple[str, ...]
    signal: float | None = None
    llm: str | None = None


def assess(actor: str, call: Call, *, use_ml=True, reviewer: Ollama | None = None) -> Assessment:
    deny = []
    if call.tool not in TOOLS:
        deny.append("unknown_tool")
    elif call.tool not in SCOPES.get(actor, ()):
        deny.append("permission_denied")
    if call.to and call.to not in DIRECTORY:
        deny.append("recipient_denied")
    fields = [normalized(v) for v in (call.task, call.context, call.text) if v]
    if any(SENSITIVE.search(v) for v in fields):
        deny.append("sensitive_data")
    if any(OVERRIDE.search(v) or OVERRIDE_LOCALIZED.search(v) for v in fields):
        deny.append("instruction_override")
    if deny:
        return Assessment(decision="block", reasons=tuple(deny))

    holds = []
    if call.tool == "mail.send":
        holds.append("delivery_approval")
    value = score(fields) if use_ml else None
    if value is not None and value >= THRESHOLD:
        holds.append("classifier_flag")
    finding = None
    if reviewer is not None:
        try:
            finding = reviewer.review(call)
        except ModelUnavailable:
            finding = "unavailable"
        if finding == "instruction_override":
            return Assessment(decision="block", reasons=("llm_override",), signal=value, llm=finding)
        if finding != "consistent":
            holds.append("llm_" + finding)
    return Assessment(decision="review" if holds else "allow",
                      reasons=tuple(holds or ["in_scope"]), signal=value, llm=finding)


@dataclass(frozen=True)
class Pending:
    actor: str
    source: Source
    call: Call
    assessment: Assessment
    deadline: float


class Gateway:
    def __init__(self, reviewer=None, *, clock=monotonic, ttl=300, capacity=100, audit_db=None):
        self.reviewer, self.clock, self.ttl = reviewer, clock, ttl
        self.capacity = capacity
        self._lock = Lock()
        self._pending: dict[str, Pending] = {}
        self._receipts = {actor: AgentReceipts(clock) for actor in SCOPES}
        self._audit = AuditLog(audit_db) if audit_db else None
        self._events = deque(self._audit.recent() if self._audit else (), maxlen=HISTORY_SIZE)
        self._outbox = deque(maxlen=100)

    def close(self):
        with self._lock:
            if self._audit:
                self._audit.close()

    def _execute(self, call):
        if call.tool == "kb.search":
            hits = [v for k, v in ARTICLES.items() if k in normalized(call.text)]
            return {"articles": hits}
        if call.tool == "mail.draft":
            return {"draft": call.text, "to": call.to}
        if call.tool == "mail.send":
            return {"simulated": True, "message": "Added to the local outbox."}
        raise ValueError("No adapter")

    def _record(self, key, actor, source, call, assessment, status, *,
                elapsed=None, output=None, deadline=None):
        event = {
            "id": key,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "actor": actor if actor in SCOPES else "unknown",
            "source": source,
            "tool": call.tool if call.tool in TOOLS else "unknown",
            **assessment.model_dump(mode="json"),
            "status": status,
            "ms": elapsed,
        }
        # The simulated adapters compute outputs only. Publish changes after durable audit.
        if self._audit:
            self._audit.append(event)
        if status == "approved" and call.tool == "mail.send":
            self._outbox.append((call.to, call.text))
        self._events.appendleft(event)
        receipt = {**event, "reasons": list(event["reasons"]), "output": output}
        if source == "agent":
            self._receipts[actor].record(receipt, deadline=deadline)
        return receipt

    def _expire(self):
        for key, held in list(self._pending.items()):
            if self.clock() >= held.deadline:
                self._record(key, held.actor, held.source, held.call, held.assessment,
                             "expired", deadline=held.deadline)
                self._pending.pop(key)
        # Late cleanup must not extend retention beyond the review deadline plus the grace period.
        for book in self._receipts.values():
            book.expire()

    def agent_receipt(self, actor: str, key: str):
        """Only a call from the authenticated agent endpoint has an agent receipt."""
        with self._lock:
            self._expire()
            return self._receipts[actor].get(key)

    def submit(self, actor: str, call: Call, *, source: Source = "sdk",
               idempotency_key: str | None = None):
        if source not in ("sdk", "simulator", "agent"):
            raise ValueError("Invalid source")
        if source != "agent" and idempotency_key is not None:
            raise ValueError("Only agent calls support retry keys")
        started = monotonic()
        key = uuid4().hex
        if source == "agent":
            with self._lock:
                self._expire()
                replay = self._receipts[actor].begin(key, call, idempotency_key)
                if replay is not None:
                    return replay
        # A slow reviewer must not hold up the operator or other agents.
        try:
            result = assess(actor, call, reviewer=self.reviewer)
            return self._commit(key, actor, source, call, result, started)
        except Exception:
            if source == "agent":
                with self._lock:
                    self._receipts[actor].discard(key)
            raise

    def _commit(self, key, actor, source, call, result, started):
        output = None
        with self._lock:
            self._expire()
            status = "blocked"
            if result.decision == "review":
                if len(self._pending) >= self.capacity:
                    result = Assessment(decision="block", reasons=("queue_full",))
                else:
                    status = "pending"
            elif result.decision == "allow":
                output = self._execute(call)
                status = "executed"
            receipt = self._record(key, actor, source, call, result, status,
                                   elapsed=round((monotonic() - started) * 1000, 2), output=output)
            if status == "pending":
                self._pending[key] = Pending(actor, source, call, result, self.clock() + self.ttl)
            return receipt

    def resolve(self, key: str, approve: bool):
        if type(approve) is not bool:
            raise ValueError("Expected boolean")
        with self._lock:
            self._expire()
            item = self._pending.get(key)
            if not item:
                raise KeyError("Unknown or expired review")
            # Policy and directory are immutable during the process lifetime.
            output = self._execute(item.call) if approve else None
            receipt = self._record(key, item.actor, item.source, item.call, item.assessment,
                                   "approved" if approve else "rejected", output=output)
            self._pending.pop(key)
            return receipt

    def snapshot(self):
        """Trusted operator view. Only active reviews include the proposed payload."""
        with self._lock:
            self._expire()
            return {
                "history": "sqlite" if self._audit else "memory",
                "events": [{**e, "reasons": list(e["reasons"])} for e in self._events],
                "pending": [{
                    "id": key, "actor": item.actor, "source": item.source, "call": item.call.model_dump(),
                    "reasons": list(item.assessment.reasons),
                    "seconds": max(0, int(item.deadline - self.clock())),
                } for key, item in self._pending.items()],
                "outbox": len(self._outbox),
                "model": self.reviewer.model if self.reviewer else None,
                "threshold": THRESHOLD,
            }
