"""The order desk's durable case store (owner: Sales).

A case outlives the release that started it: a quote made by the candidate may
be confirmed hours later by production, after a rollback. So every case records
its schema version and, for each step, the release that took it. A release
declares the case schema it writes and the oldest it can read; a rollback is
safe only if production can read every case the candidate wrote.
"""
import json
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1


class Cases:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.execute("create table if not exists cases (order_id text primary key, schema_version int, status text, "
                        "reservation_id text, rep text, started_by text, history text)")

    def open(self, order_id, release, rep, status, reservation_id, at, schema_version=SCHEMA_VERSION):
        h = [{"at": at, "release": release, "event": status}]
        self.db.execute("insert or replace into cases values (?,?,?,?,?,?,?)",
                        (order_id, schema_version, status, reservation_id, rep, release, json.dumps(h)))
        self.db.commit()

    def update(self, order_id, release, status, at):
        h = json.loads(self.db.execute("select history from cases where order_id=?", (order_id,)).fetchone()[0])
        h.append({"at": at, "release": release, "event": status})
        self.db.execute("update cases set status=?, history=? where order_id=?", (status, json.dumps(h), order_id))
        self.db.commit()

    def in_progress(self, started_by=None):
        q = "select order_id, reservation_id, rep, started_by from cases where status='quoted'"
        rows = self.db.execute(q).fetchall()
        return [r for r in rows if started_by is None or r[3] == started_by]

    def schema_versions(self, started_by):
        return {v for v, in self.db.execute("select distinct schema_version from cases where started_by=?", (started_by,))}

    def all(self):
        cols = ["order_id", "schema_version", "status", "reservation_id", "rep", "started_by", "history"]
        return [dict(zip(cols, r)) | {"history": json.loads(r[6])} for r in self.db.execute("select * from cases")]
