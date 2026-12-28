"""Bounded operator history. Only receive redacted event metadata from Gateway."""
import json
import sqlite3
from datetime import datetime, timezone

HISTORY_SIZE = 500


class AuditUnavailable(Exception):
    """A state transition could not be committed."""


class AuditLog:
    def __init__(self, path):
        # The gateway lock serializes access from FastAPI's worker threads.
        self.db = sqlite3.connect(path, timeout=1, check_same_thread=False)
        try:
            self.db.execute("PRAGMA locking_mode = EXCLUSIVE")
            with self.db:
                self.db.execute("BEGIN EXCLUSIVE")
                self.db.execute("CREATE TABLE IF NOT EXISTS aegis_events "
                                "(seq INTEGER PRIMARY KEY, event TEXT NOT NULL)")
                # Keep open IDs even if a burst of calls rotates their initial events out.
                self.db.execute("CREATE TABLE IF NOT EXISTS aegis_open "
                                "(id TEXT PRIMARY KEY, event TEXT NOT NULL)")
                rows = self.db.execute("SELECT event FROM aegis_open ORDER BY rowid").fetchall()
                for (raw,) in rows:
                    event = json.loads(raw)
                    event.update(status="interrupted", ms=None,
                                 at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                    self._insert(json.dumps(event))
                self.db.execute("DELETE FROM aegis_open")
                self._trim()
        except Exception:
            self.db.close()
            raise

    def _insert(self, raw):
        self.db.execute("INSERT INTO aegis_events(event) VALUES (?)", (raw,))

    def _trim(self):
        self.db.execute("DELETE FROM aegis_events WHERE seq <= "
                        "(SELECT seq FROM aegis_events ORDER BY seq DESC LIMIT 1 OFFSET ?)",
                        (HISTORY_SIZE,))

    def append(self, event):
        raw = json.dumps(event, allow_nan=False)
        try:
            with self.db:
                self._insert(raw)
                if event["status"] == "pending":
                    self.db.execute("INSERT INTO aegis_open VALUES (?, ?)", (event["id"], raw))
                elif event["decision"] == "review":
                    self.db.execute("DELETE FROM aegis_open WHERE id = ?", (event["id"],))
                self._trim()
        except sqlite3.Error as exc:
            raise AuditUnavailable() from exc

    def recent(self):
        return [json.loads(raw) for (raw,) in self.db.execute(
            "SELECT event FROM aegis_events ORDER BY seq DESC LIMIT ?", (HISTORY_SIZE,)
        )]

    def close(self):
        self.db.close()
