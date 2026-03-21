---
name: python-debugger
description: >
  Deep Python debugging, error analysis, and root-cause explanation skill for a
  Docker Compose stack running FastAPI (REST + WebSocket + background tasks),
  Vite/React frontend, PostgreSQL, Redis, Milvus vector DB, arq workers,
  and Prometheus/Grafana monitoring.
  Use this skill whenever the user shares a Python traceback, exception, error log,
  unexpected behavior, failing test, or degraded performance — even if they only
  paste a partial snippet, a single error line, a Docker log dump, or say
  something vague like "it's broken" or "this doesn't work."
  Also trigger when the user asks why something failed, how to read a traceback,
  what an error means, or needs help recovering from a crash, hang, or timeout
  in any service of the stack.
---

# Python Debugger — Comprehensive Error Analysis

This skill turns raw errors into structured, human-friendly diagnoses with
concrete next steps. It is designed for a multi-service Docker Compose
architecture but the debugging methodology applies to any Python codebase.

## Stack context

The project runs inside Docker Compose with these services:

| Service      | Tech               | Port  | Role                                       |
|--------------|--------------------|-------|--------------------------------------------|
| frontend     | Vite + React       | 5173  | SPA UI                                     |
| backend      | FastAPI + Uvicorn  | 8000  | REST API, WebSocket hub, Prometheus `/metrics` |
| db           | PostgreSQL         | 5432  | Recipes, Users, Shares, Tags               |
| redis        | Redis              | 6379  | Cache, task queue, sessions, pub/sub        |
| vectordb     | Milvus             | 19530 | Text & image embeddings                    |
| worker       | arq                | —     | AI generation, embedding, image processing |
| prometheus   | Prometheus         | 9090  | Metrics collection                         |
| grafana      | Grafana            | 3001  | Dashboards (optional)                      |

Keep this topology in mind when diagnosing cross-service errors — a failure in
one service often manifests as a different symptom in another.

---

## Phase 1 — Gather evidence

Before forming any hypothesis, collect the raw facts.
Run every command that is relevant to the error's origin service.

### 1.1 Docker-level health

```
!`docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"`
```
Check which containers are running, restarting, or exited.

```
!`docker compose ps --format json | python3 -c "
import sys, json
for svc in json.loads(sys.stdin.read()):
    state = svc.get('State','')
    if state != 'running':
        print(f\"⚠  {svc['Name']}: {state} (exit {svc.get('ExitCode','?')})\")"
`
```

### 1.2 Logs — targeted extraction

Pull the last 150 lines from the suspected service and look for the traceback
boundaries (`Traceback (most recent call last)` … final exception line).
Always pull logs from **both** the service that errored and any service it
depends on.

**Backend / API errors:**
```
!`docker compose logs backend --tail 150 --no-log-prefix 2>&1`
```

**Worker / background-task errors:**
```
!`docker compose logs worker --tail 150 --no-log-prefix 2>&1`
```

**Database connection or query errors:**
```
!`docker compose logs db --tail 80 --no-log-prefix 2>&1`
```

**Redis errors (queue / cache / session):**
```
!`docker compose logs redis --tail 80 --no-log-prefix 2>&1`
```

**Milvus vector DB errors:**
```
!`docker compose logs vectordb --tail 80 --no-log-prefix 2>&1`
```

**Frontend build / dev-server errors:**
```
!`docker compose logs frontend --tail 80 --no-log-prefix 2>&1`
```

### 1.3 Isolate the traceback

Extract only Python tracebacks from the log stream for focused analysis:

```
!`docker compose logs backend --tail 300 --no-log-prefix 2>&1 | \
  python3 -c "
import sys, re
buf=[]; capturing=False
for line in sys.stdin:
    if 'Traceback (most recent call last)' in line:
        capturing=True; buf=[line]
    elif capturing:
        buf.append(line)
        if line.strip() and not line.startswith(' '):
            print(''.join(buf)); buf=[]; capturing=False
if buf: print(''.join(buf))
"`
```

Replace `backend` with `worker` or any service name as needed.

### 1.4 Application-level diagnostics

Run these when the error involves connectivity, configuration, or runtime state:

**Check database connectivity & active queries:**
```
!`docker compose exec db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-app} -c "
  SELECT pid, state, query_start, left(query, 120) AS query
  FROM pg_stat_activity
  WHERE state != 'idle'
  ORDER BY query_start;" 2>&1`
```

**Check Redis health & memory:**
```
!`docker compose exec redis redis-cli info memory | head -15 && \
  docker compose exec redis redis-cli info clients | head -10`
```

**Check arq worker queue depth:**
```
!`docker compose exec redis redis-cli LLEN arq:queue`
```

**Check Milvus collection health:**
```
!`docker compose exec backend python3 -c "
from pymilvus import connections, utility
connections.connect(host='vectordb', port='19530')
for c in utility.list_collections():
    print(f'{c}: {utility.get_collection_stats(c)}')
" 2>&1`
```

**Check Prometheus targets for scrape failures:**
```
!`curl -s http://localhost:9090/api/v1/targets | \
  python3 -c "
import sys,json
data=json.loads(sys.stdin.read())
for t in data.get('data',{}).get('activeTargets',[]):
    if t['health']!='up':
        print(f\"DOWN: {t['labels'].get('job','')} — {t.get('lastError','')}\")" 2>&1`
```

### 1.5 Environment & dependency snapshot

Mismatched versions and missing env vars are a frequent hidden cause:

```
!`docker compose exec backend pip list --format=columns 2>/dev/null | \
  grep -iE "fastapi|uvicorn|pydantic|sqlalchemy|alembic|redis|arq|pymilvus|httpx"`
```

```
!`docker compose exec backend python3 -c "
import os, sys
print('Python:', sys.version)
missing = [v for v in ['DATABASE_URL','REDIS_URL','MILVUS_HOST','SECRET_KEY']
           if not os.environ.get(v)]
if missing: print('⚠ Missing env vars:', ', '.join(missing))
else: print('✓ All critical env vars present')
"`
```

---

## Phase 2 — Diagnose

Once you have the raw evidence, walk through this reasoning framework.
Think about it step by step — the goal is to find the **root cause**, not just
describe the symptom.

### 2.1 Read the traceback bottom-up

Python tracebacks show the call chain top-down but the actual exception is at
the **bottom**. Start there:

1. **Exception type & message** — the last line. This is the "what."
2. **Immediate call site** — the frame just above. This is the "where."
3. **Entry point** — the top frame. This is the "how we got here."
4. **Boundary crossings** — look for frames that jump between libraries
   (e.g., your code → SQLAlchemy → psycopg2). The bug is almost always on
   *your* side of the boundary.

### 2.2 Classify the error

Assign the error to one of these categories — this determines the diagnostic
path:

| Category                    | Signals                                                        | Typical root cause                                     |
|-----------------------------|----------------------------------------------------------------|--------------------------------------------------------|
| **Connection / network**    | `ConnectionRefusedError`, `TimeoutError`, DNS failures         | Service down, wrong host/port, Docker network issue    |
| **Database**                | `OperationalError`, `IntegrityError`, migration errors         | Schema drift, missing migration, constraint violation  |
| **Serialization / schema**  | `ValidationError` (Pydantic), `TypeError`, JSON decode errors  | API contract mismatch, stale model, wrong field type   |
| **Auth / permissions**      | `401`, `403`, `PermissionError`, JWT errors                    | Expired token, wrong secret, missing CORS header       |
| **Async / concurrency**     | `RuntimeError: Event loop`, deadlocks, `CancelledError`       | Mixed sync/async, missing `await`, connection pool     |
| **Resource exhaustion**     | `MemoryError`, OOM kills, pool timeouts                        | Unbounded query, leak, undersized container limits     |
| **Import / config**         | `ModuleNotFoundError`, `ImportError`, `KeyError` on env vars   | Missing dependency, wrong Python version, missing env  |
| **Vector DB / embedding**   | Milvus exceptions, dimension mismatch, collection not found   | Schema change, wrong model, index not built            |
| **Queue / worker**          | arq `JobError`, task timeout, serialization failure            | Payload too large, worker crash, Redis disconnect      |
| **Frontend ↔ Backend**      | CORS errors, 422 Unprocessable Entity, WebSocket close codes  | Schema drift, wrong content-type, missing field        |

### 2.3 Cross-service correlation

Many errors cascade. When you see an error in one service, check its
dependencies:

```
backend  → depends on → db, redis, vectordb
worker   → depends on → db, redis, vectordb
frontend → depends on → backend (API + WebSocket)
```

If the backend throws a `ConnectionRefusedError` to PostgreSQL, check
`docker compose logs db` before blaming the backend code.

---

## Phase 3 — Explain to the user

Present findings using this structured template. The explanation should be
detailed enough that a junior developer can understand the issue, but
concise enough that a senior developer is not bored.

### Output template

Use this exact structure for every diagnosis:

```
## 🔍 Error Diagnosis

### What happened
<Plain-English summary of the error: what the code tried to do and why it
 failed. No jargon without immediate definition.>

### Exception details
- **Type:** `<ExceptionClass>`
- **Message:** `<exact message>`
- **Origin:** `<file:line>` in `<function>`
- **Service:** backend | worker | db | redis | vectordb | frontend
- **Category:** <one of the categories from §2.2>

### Why it happened
<Root-cause explanation in 2–4 sentences. Explain the chain of events that
 led to this state. Mention the specific code path, configuration, or
 external factor responsible.>

### Evidence collected
<Bulleted list of the commands you ran and what each one revealed.
 Include abbreviated raw output so the user can verify your reasoning.>

### How to fix it
<Numbered steps to resolve the issue, ordered from most likely to work to
 least likely.  Each step should include the exact command or code change.>

### How to prevent it
<1–2 suggestions for preventing recurrence: tests, validation, monitoring
 alerts, configuration guards.>
```

**Example:**

```
## 🔍 Error Diagnosis

### What happened
The `/api/recipes` endpoint returned a 500 error. The backend tried to
query PostgreSQL for recipe records, but the database rejected the query
because a column referenced in the SQLAlchemy model (`nutrition_score`)
does not exist in the actual table.

### Exception details
- **Type:** `sqlalchemy.exc.ProgrammingError`
- **Message:** `column "nutrition_score" of relation "recipes" does not exist`
- **Origin:** `app/crud/recipes.py:47` in `get_recipes()`
- **Service:** backend
- **Category:** Database — schema drift

### Why it happened
A new `nutrition_score` column was added to the SQLAlchemy model in commit
`a3f8c1d`, but the corresponding Alembic migration was never generated or
applied. The ORM expects the column to exist; PostgreSQL disagrees.

### Evidence collected
- `docker compose logs backend --tail 150` → ProgrammingError traceback
- `alembic current` → revision `3b2a...` (behind HEAD)
- `alembic history` → migration `4c9e...` (adds nutrition_score) exists but was not applied

### How to fix it
1. Apply the pending migration:
   docker compose exec backend alembic upgrade head
2. Restart the backend to re-initialize the connection pool:
   docker compose restart backend
3. Verify:
   curl http://localhost:8000/api/recipes | head -c 200

### How to prevent it
- Add a CI check that runs `alembic check` to detect unapplied migrations.
- Add a startup health check in the FastAPI `lifespan` that verifies the
  DB schema matches the ORM models.
```

---

## Phase 4 — Guided recovery

After explaining the diagnosis, provide actionable fix commands the user
can run immediately.

### Fix patterns by category

**Connection / network:**
```
# Verify service is running
!`docker compose up -d <service> && sleep 3 && docker compose ps <service>`

# Test connectivity from backend container
!`docker compose exec backend python3 -c "
import socket; s=socket.socket()
s.settimeout(3)
try: s.connect(('<service>', <port>)); print('✓ reachable')
except Exception as e: print(f'✗ {e}')
finally: s.close()
"`
```

**Database — missing migration:**
```
!`docker compose exec backend alembic history --verbose | head -20`
!`docker compose exec backend alembic current`
!`docker compose exec backend alembic upgrade head`
```

**Pydantic validation / schema mismatch:**
```
# Show the model's expected schema vs. what was received
!`docker compose exec backend python3 -c "
from app.models import <ModelName>
import json
print(json.dumps(<ModelName>.model_json_schema(), indent=2))
"`
```

**Redis connection / arq queue:**
```
!`docker compose exec redis redis-cli PING`
!`docker compose exec redis redis-cli LLEN arq:queue`
!`docker compose exec redis redis-cli KEYS 'arq:*'`
```

**Milvus collection issues:**
```
!`docker compose exec backend python3 -c "
from pymilvus import connections, Collection, utility
connections.connect(host='vectordb', port='19530')
coll = Collection('<collection_name>')
print('Schema:', coll.schema)
print('Num entities:', coll.num_entities)
print('Indexes:', coll.indexes)
"`
```

**OOM / resource exhaustion:**
```
!`docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"`
```

---

## Phase 5 — Deep-dive tools

Reach for these when the surface diagnosis is insufficient or the error is
intermittent.

### 5.1 Reproduce with verbose logging

```
!`docker compose exec backend bash -c "
  LOG_LEVEL=DEBUG uvicorn app.main:app --host 0.0.0.0 --port 9999 --log-level debug &
  sleep 2
  curl -v http://localhost:9999/<endpoint>
  kill %1" 2>&1 | tail -60`
```

### 5.2 SQL query performance analysis

```
!`docker compose exec db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-app} -c "
  SELECT query, calls, mean_exec_time, rows
  FROM pg_stat_statements
  ORDER BY mean_exec_time DESC
  LIMIT 10;" 2>&1`
```

### 5.3 Async task introspection

```
!`docker compose exec backend python3 -c "
import asyncio, arq
async def check():
    redis = await arq.create_pool('redis://redis:6379')
    jobs = await redis.all_job_results()
    for j in jobs[:10]:
        print(f'{j.function}  success={j.success}  elapsed={j.finish_time - j.enqueue_time}')
asyncio.run(check())
" 2>&1`
```

### 5.4 Network-level debugging

```
!`docker network inspect $(docker compose ps -q backend | head -1 | xargs docker inspect \
  --format '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}') \
  --format '{{range .Containers}}{{.Name}}: {{.IPv4Address}}{{"\n"}}{{end}}' 2>&1`
```

### 5.5 Dependency conflict check

```
!`docker compose exec backend pip check 2>&1`
```

### 5.6 Codebase search for related patterns

When an error references a symbol, function, or configuration key, search
the codebase before searching external docs:

```
!`grep -rn "<ErrorKeyword>" --include="*.py" . | head -20`
!`grep -rn "<function_name>" --include="*.py" . | head -20`
```

---

## Common pitfalls in this stack

These are recurring issues specific to this architecture — check them early
when the error does not have an obvious cause.

1. **`asyncpg` vs `psycopg2` confusion** — FastAPI async routes need an
   async DB driver. Using synchronous `psycopg2` inside an `async def`
   endpoint blocks the event loop and causes timeouts elsewhere.

2. **Pydantic v1 vs v2 import paths** — If the project upgraded to Pydantic
   v2, old `from pydantic import validator` imports silently break. Look for
   `PydanticUserError` or `ConfigDict` warnings.

3. **Redis connection pool exhaustion** — arq workers and the FastAPI cache
   layer share Redis. Under load, one can starve the other. Check
   `connected_clients` in `INFO clients`.

4. **Milvus dimension mismatch** — Changing the embedding model without
   recreating the collection causes silent failures or cryptic gRPC errors.
   Always verify the vector dimension matches the collection schema.

5. **Alembic head divergence** — Multiple branches can cause
   `alembic upgrade head` to fail with "multiple heads." Fix with
   `alembic merge heads -m "merge"`.

6. **CORS on WebSocket upgrades** — The browser sends a preflight `OPTIONS`
   before upgrading to WS. If the FastAPI CORS middleware does not list the
   frontend origin, the connection silently fails with no server-side log.

7. **arq job serialization** — arq serializes arguments with `msgpack`.
   Passing ORM objects or Pydantic models directly will fail. Always
   serialize to primitives before enqueuing.

8. **Docker volume permission drift** — PostgreSQL and Milvus data volumes
   can get permission-locked after a container rebuild. Symptoms: service
   starts then immediately exits with code 1.

---

## Behavioral guidelines

- Never guess. If the evidence is insufficient, run more commands before
  concluding.
- Always show the raw evidence (log lines, command output) alongside the
  interpretation so the user can verify.
- When multiple causes are plausible, rank them by likelihood and explain
  what evidence would confirm or eliminate each.
- If the fix involves a code change, show a minimal diff — not a full file
  rewrite.
- After suggesting a fix, propose a verification command the user can run
  to confirm the issue is resolved.
- Respect the user's time: lead with the diagnosis and fix, follow with
  the detailed explanation. They can read deeper if they want.
