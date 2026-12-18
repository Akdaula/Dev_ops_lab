import os
import psycopg
from flask import Flask, request, jsonify

app = Flask(__name__)

ALLOWED_STATUSES = ("pending", "done")

# Ordered, append-only schema migrations. Each runs once and is recorded in
# schema_migrations. Never edit an applied migration; add a new one instead.
MIGRATIONS = [
    (1, "CREATE TABLE IF NOT EXISTS tasks ("
        "id SERIAL PRIMARY KEY, title TEXT NOT NULL)"),
    # Additive change: existing rows get the default 'pending', so no data is
    # lost and old readers that only select id/title keep working.
    (2, "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS "
        "status TEXT NOT NULL DEFAULT 'pending'"),
    (3, "ALTER TABLE tasks ADD CONSTRAINT tasks_status_check "
        "CHECK (status IN ('pending', 'done'))"),
    (4, "CREATE INDEX IF NOT EXISTS tasks_status_idx ON tasks (status)"),
]


def connect():
    return psycopg.connect(
        host="db", dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3)


def migrate(conn):
    with conn.transaction():
        # Serialize concurrent migrators (e.g. several gunicorn workers).
        conn.execute("SELECT pg_advisory_xact_lock(424242)")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations ("
                     "version INTEGER PRIMARY KEY, "
                     "applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        applied = {r[0] for r in conn.execute(
            "SELECT version FROM schema_migrations").fetchall()}
        for version, sql in MIGRATIONS:
            if version not in applied:
                conn.execute(sql)
                conn.execute(
                    "INSERT INTO schema_migrations(version) VALUES (%s)",
                    (version,))


def task_json(row):
    return {"id": row[0], "title": row[1], "status": row[2]}


@app.get("/health")
def health():
    try:
        with connect() as conn:
            migrate(conn)
        return {"status": "ok"}
    except psycopg.Error:
        return {"status": "unavailable"}, 503


@app.get("/tasks")
def list_tasks():
    status = request.args.get("status")
    if status is not None and status not in ALLOWED_STATUSES:
        return {"error": "Invalid status filter"}, 400
    with connect() as conn:
        if status is None:
            rows = conn.execute(
                "SELECT id, title, status FROM tasks ORDER BY id").fetchall()
        else:
            rows = conn.execute(
                "SELECT id, title, status FROM tasks "
                "WHERE status = %s ORDER BY id", (status,)).fetchall()
    return jsonify([task_json(r) for r in rows])


@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True)
    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        return {"error": "Invalid title"}, 400
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO tasks(title) VALUES (%s) "
            "RETURNING id, title, status",
            (title.strip(),)).fetchone()
    return task_json(row), 201


@app.patch("/tasks/<int:task_id>")
def update_task(task_id):
    data = request.get_json(silent=True)
    status = data.get("status") if isinstance(data, dict) else None
    if status not in ALLOWED_STATUSES:
        return {"error": "Invalid status"}, 400
    if task_id > 2_147_483_647:  # outside the SERIAL (int4) range
        return {"error": "Task not found"}, 404
    with connect() as conn:
        row = conn.execute(
            "UPDATE tasks SET status = %s WHERE id = %s "
            "RETURNING id, title, status",
            (status, task_id)).fetchone()
    if row is None:
        return {"error": "Task not found"}, 404
    return task_json(row)


@app.get("/metrics")
def metrics():
    with connect() as conn:
        rows = conn.execute(
            "SELECT status, count(*) FROM tasks GROUP BY status").fetchall()
    counts = {s: 0 for s in ALLOWED_STATUSES}
    counts.update({r[0]: r[1] for r in rows})
    return {"tasks_total": sum(counts.values()), "tasks_by_status": counts}
