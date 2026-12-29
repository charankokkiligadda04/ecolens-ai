# Temporal integration for EcoLens AI (household waste plan)

When a step fails, Temporal retries it. When the process crashes, the workflow resumes from the last saved step instead of starting over. Temporal calls this durable execution, and it is open source (MIT).

## Process

**Household waste management plan generation**

- Service file: `backend/app/services/waste_service.py`
- Existing method: `WasteService.generate_household_plan(...)`
- HTTP entry point: `POST /api/plans/household` in `backend/app/routers/tools.py`

The app code is unchanged. The workflow below uses lazy activity wrappers that import the existing app functions only when a real activity runs.

## Activities and retryable failures

1. `search_waste_rules` - wraps `rag_service.search(query)` to retrieve waste rules. Can fail on a network error when `EMBEDDING_MODE=hf_api`, or on a temporary embedding/index error.
2. `generate_plan_text` - wraps `llm_service.chat_text(... json_mode=True, max_tokens=2400)` to draft the plan JSON. Can fail on LLM rate limits, timeouts, or upstream 5xx errors.
3. `parse_plan` - wraps `extract_json(raw)` to parse the model reply. Can fail when the model returns truncated or invalid JSON.
4. `save_household_plan` - wraps `db.save_plan(record)` to store the plan. Can fail on transient MongoDB connection errors.

Every `workflow.execute_activity` call uses `RetryPolicy(maximum_attempts=5)` so a failed step is retried before the workflow fails. Inputs and results are plain dicts and contain no secrets, password hashes, or tokens.

## Files

- `temporal/activities.py` - `@activity.defn` wrappers for the four steps; app imports are inside the function bodies.
- `temporal/workflows.py` - `HouseholdPlanWorkflow`; awaits each activity with a start-to-close timeout and retry policy. Workflow code is deterministic: network, file, database, and LLM calls live only in activities.
- `temporal/worker.py` - connects to `localhost:7233` (or the Temporal connect config) and runs a `Worker` for the workflow and activities.
- `temporal/starter.py` - connects a `Client` and starts `HouseholdPlanWorkflow`.
- `temporal/server.py` - starts a local Temporal dev server with the Web UI at http://localhost:8233 and stays running.
- `temporal/check.py` - isolated test on a local dev server with stand-in activities. One stand-in fails once, then succeeds. It makes no real calls.

Workflows stay deterministic. Never call network, file, database, or LLM code directly in a workflow; add an activity instead.

## Run the isolated test

From the project root, with the project interpreter (includes `backend/.venv`):

```powershell
backend\.venv\Scripts\python.exe -B temporal\check.py
```

`check.py` uses `WorkflowEnvironment.start_local` with stand-ins only. It does not call Groq, MongoDB, or the HTTP API.

## Run the stack locally (three terminals)

The files use `backend/.venv` when run with Windows. Entry scripts relaunch through `backend/.venv\Scripts\python.exe` if `temporalio` is not importable.

Terminal 1 - local Temporal server and Web UI:

```powershell
backend\.venv\Scripts\python.exe temporal\server.py
```

Open http://localhost:8233 for the Web UI. The server keeps its history in memory and is for development only. Press Ctrl+C to shut it down.

Terminal 2 - worker (needs the backend app dependencies installed in `backend/.venv`):

```powershell
backend\.venv\Scripts\python.exe temporal\worker.py
```

Terminal 3 - starter (needs the backend app dependencies and backend environment, including LLM credentials and database settings):

```powershell
backend\.venv\Scripts\python.exe temporal\starter.py
```

**Real starter effects:** `starter.py` runs the real activities. It calls the RAG search, makes a real LLM request (Groq or configured fallback), and writes a plan record to the configured database. Do not point it at production data unless that is intended.

**Idempotency:** Temporal retries activities automatically. If a step can have side effects, pass an idempotency key (for example the workflow ID) with the input and let the callee deduplicate. The existing `db.save_plan` has no idempotency key, so a retried save after a partial success could write a duplicate plan; the workflow uses retries only for transient failures.

## Current status

The app is unchanged and does not call Temporal until you wire the workflow in. Planned workflow entry: `HouseholdPlanWorkflow.run`.

Learn more: https://learn.temporal.io/getting_started/python/
