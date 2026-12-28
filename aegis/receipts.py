"""Short-lived agent results, accessed only under the gateway lock."""
import re
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256

RETRY_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
REQUEST_ID = re.compile(r"[0-9a-f]{32}")


class RetryConflict(Exception):
    """A retry key already identifies different arguments."""


class InProgress(Exception):
    """The first submission is still being assessed."""


class ReceiptsFull(Exception):
    """Do not evict an active retry key to make room for another submission."""


@dataclass
class Entry:
    retry_key: str | None
    fingerprint: bytes | None
    receipt: dict | None = None
    expires: float | None = None


class AgentReceipts:
    """One book per agent identity. Pending calls keep their slot through review."""

    def __init__(self, clock, retention=300, capacity=500):
        self.clock, self.retention, self.capacity = clock, retention, capacity
        self._entries: dict[str, Entry] = {}
        self._keys: dict[str, str] = {}

    def discard(self, key):
        entry = self._entries.pop(key)
        if entry.retry_key is not None:
            del self._keys[entry.retry_key]

    def expire(self):
        now = self.clock()
        for key, entry in list(self._entries.items()):
            if entry.expires is not None and now >= entry.expires:
                self.discard(key)

    def begin(self, key, call, retry_key):
        """Reserve before inference so racing retries cannot submit twice."""
        fingerprint = None
        if retry_key is not None:
            if not RETRY_KEY.fullmatch(retry_key):
                raise ValueError("Invalid idempotency key")
            fingerprint = sha256(call.model_dump_json().encode()).digest()
            previous = self._keys.get(retry_key)
            if previous is not None:
                if self._entries[previous].fingerprint != fingerprint:
                    raise RetryConflict()
                receipt = self.get(previous)
                # Draft output is the caller's own text. Rebuild only on an exact retry.
                if call.tool == "mail.draft" and receipt["status"] in ("executed", "approved"):
                    receipt["output"] = {"draft": call.text, "to": call.to}
                return receipt
        if len(self._entries) >= self.capacity:
            raise ReceiptsFull()
        self._entries[key] = Entry(retry_key, fingerprint)
        if retry_key is not None:
            self._keys[retry_key] = key
        return None

    def record(self, receipt, *, deadline=None):
        entry = self._entries[receipt["id"]]
        # Only static articles and the simulated delivery confirmation are safe to cache.
        if receipt["tool"] not in ("kb.search", "mail.send"):
            receipt = {**receipt, "output": None}
        entry.receipt = deepcopy(receipt)
        if receipt["status"] != "pending":
            closed = self.clock() if deadline is None else deadline
            entry.expires = closed + self.retention

    def get(self, key):
        receipt = self._entries[key].receipt
        if receipt is None:
            raise InProgress()
        return deepcopy(receipt)
