"""The case store: the disruption case's system of record (owner: contact-centre platform).

A SQLite database, so that a case survives channel changes, agent changes and
restarts, and a person in the contact centre sees exactly what the agents saw.
Every change goes through hand_off or a named update, and each write checks
the version it read, so two parties can never overwrite each other's work.
"""
import json
import sqlite3
import threading
from pathlib import Path

from .case import DisruptionCase, hand_off

DATA = Path(__file__).resolve().parents[1] / "data"


class Conflict(RuntimeError):
    pass


class CaseStore:
    def __init__(self, path: Path | str = DATA / "cases.db"):
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS cases (case_id TEXT PRIMARY KEY, version INTEGER, body TEXT);
            CREATE TABLE IF NOT EXISTS bookings (booking_ref TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS events (case_id TEXT, at TEXT, kind TEXT, body TEXT);""")

    # -- bookings (read-only reference data) --------------------------------------------
    def load_bookings(self, bookings: dict) -> None:
        with self.lock, self.db:
            self.db.executemany("INSERT OR REPLACE INTO bookings VALUES (?, ?)",
                                [(k, json.dumps(v)) for k, v in bookings.items()])

    def booking(self, ref: str) -> dict:
        row = self.db.execute("SELECT body FROM bookings WHERE booking_ref = ?", (ref,)).fetchone()
        return json.loads(row[0]) if row else {}

    # -- cases ---------------------------------------------------------------------------
    def create(self, case: DisruptionCase) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO cases VALUES (?, 1, ?)",
                            (case.case_id, case.model_dump_json()))

    def get(self, case_id: str) -> tuple[DisruptionCase, int]:
        row = self.db.execute("SELECT body, version FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not row:
            raise KeyError(case_id)
        return DisruptionCase.model_validate_json(row[0]), row[1]

    def save(self, case: DisruptionCase, version: int) -> None:
        with self.lock, self.db:
            cur = self.db.execute("UPDATE cases SET body = ?, version = version + 1 "
                                  "WHERE case_id = ? AND version = ?",
                                  (case.model_dump_json(), case.case_id, version))
            if cur.rowcount != 1:
                raise Conflict(f"case {case.case_id} changed since it was read")

    def update(self, case_id: str, actor: str, **fields) -> DisruptionCase:
        """Change fields of a case, but only for its current owner."""
        case, version = self.get(case_id)
        if case.owner != actor:
            raise PermissionError(f"{actor} does not own case {case_id}; {case.owner} does")
        new = case.model_copy(update=fields)
        self.save(new, version)
        return new

    def hand_off(self, case_id: str, actor: str, to_stage: str, to_owner: str, note: str) -> DisruptionCase:
        case, version = self.get(case_id)
        if case.owner != actor:
            raise PermissionError(f"{actor} does not own case {case_id}; {case.owner} does")
        new = hand_off(case, to_stage, to_owner, note)      # Listing 9.2's rules
        self.save(new, version)
        return new

    def log(self, case_id: str, at: str, kind: str, **body) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT INTO events VALUES (?, ?, ?, ?)", (case_id, at, kind, json.dumps(body)))

    def events(self, case_id: str | None = None) -> list[dict]:
        q = "SELECT case_id, at, kind, body FROM events" + (" WHERE case_id = ?" if case_id else "")
        rows = self.db.execute(q + " ORDER BY rowid", (case_id,) if case_id else ()).fetchall()
        return [{"case_id": c, "at": a, "kind": k, **json.loads(b)} for c, a, k, b in rows]

    def all_cases(self) -> list[DisruptionCase]:
        return [DisruptionCase.model_validate_json(r[0]) for r in self.db.execute("SELECT body FROM cases")]


_default: CaseStore | None = None


def get_store() -> CaseStore:
    global _default
    if _default is None:
        _default = CaseStore()
    return _default


def use_store(store: CaseStore) -> None:
    global _default
    _default = store
