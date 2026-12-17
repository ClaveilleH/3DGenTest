"""Registre SQLite des tentatives et des notes. C'est lui qui permet la reprise."""
import json
import sqlite3
import time

MAX_ERRORS = 3
FIELDS = ("duration", "previews", "usage", "error", "dir", "timed_out", "partial", "stats")
JSON_FIELDS = ("usage", "stats")


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY, stage_id TEXT, parent_id TEXT, label TEXT, model_key TEXT, role TEXT,
                rep INTEGER, provider TEXT, status TEXT, started REAL, ended REAL, duration REAL,
                previews INTEGER, usage TEXT, error TEXT, dir TEXT, timed_out INTEGER, partial INTEGER,
                stats TEXT)""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS ratings (
                stage_id TEXT PRIMARY KEY, resemblance INTEGER, finish INTEGER, rated_at REAL)""")

    def close(self):
        self.db.close()

    def start(self, stage, provider):
        with self.db:
            return self.db.execute(
                "INSERT INTO attempts (stage_id, parent_id, label, model_key, role, rep, provider, status, started)"
                " VALUES (?,?,?,?,?,?,?,'running',?)",
                (stage.id, stage.parent_id, stage.label, stage.model_key, stage.role, stage.rep, provider,
                 time.time())).lastrowid

    def finish(self, attempt_id, status, **fields):
        assert set(fields) <= set(FIELDS), fields
        for name in JSON_FIELDS:
            if name in fields:
                fields[name] = json.dumps(fields[name])
        columns = "".join(f", {name}=?" for name in fields)
        with self.db:
            self.db.execute(f"UPDATE attempts SET status=?, ended=?{columns} WHERE id=?",
                            (status, time.time(), *fields.values(), attempt_id))

    def attempts(self, stage_id=None):
        query, args = "SELECT * FROM attempts", ()
        if stage_id:
            query, args = query + " WHERE stage_id=?", (stage_id,)
        out = []
        for row in self.db.execute(query + " ORDER BY id", args):
            item = dict(row)
            item["usage"] = json.loads(item["usage"] or "[]")
            item["stats"] = json.loads(item["stats"] or "{}")
            out.append(item)
        return out

    def done_attempt(self, stage_id):
        done = [a for a in self.attempts(stage_id) if a["status"] == "done"]
        return done[-1] if done else None

    def state(self, stage_id):
        statuses = [r[0] for r in self.db.execute("SELECT status FROM attempts WHERE stage_id=?", (stage_id,))]
        if "done" in statuses:
            return "done"
        if "failed" in statuses:
            return "failed"
        return "blocked" if statuses.count("error") >= MAX_ERRORS else "pending"

    def recover(self):
        """Les tentatives restées « running » viennent d'un arrêt brutal."""
        with self.db:
            self.db.execute("UPDATE attempts SET status='interrupted' WHERE status='running'")

    def retry(self):
        """Relance les échecs et les étapes bloquées, sans effacer les tokens dépensés."""
        with self.db:
            self.db.execute("UPDATE attempts SET status='discarded' WHERE status IN ('failed','error')")

    def rate(self, stage_id, resemblance, finish):
        if not all(1 <= v <= 5 for v in (resemblance, finish)):
            raise ValueError("les notes vont de 1 à 5")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ratings VALUES (?,?,?,?)",
                            (stage_id, resemblance, finish, time.time()))

    def ratings(self):
        return {r["stage_id"]: (r["resemblance"], r["finish"])
                for r in self.db.execute("SELECT * FROM ratings")}
