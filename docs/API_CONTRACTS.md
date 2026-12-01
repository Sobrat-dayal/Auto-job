# AUTONOM — API Contracts & Inter-Process Specifications

This document defines the formal API contracts between the Tauri desktop client, the React frontend, and the Python FastAPI agent backend service.

---

## 1. REST Endpoints (Python FastAPI Service)

The Python backend listens on `http://127.0.0.1:8765` by default (configurable via `AUTONOM_PORT`).

### 1.1 Core System & Health Endpoints (API v1)

> _Routing Note_: Canonical endpoints are versioned under `/api/v1/*`. `/api/health` aliases to `/api/v1/health`.

#### `GET /api/v1/health` (or `/api/health`)

Returns actual service health, uptime, environment, and loopback enforcement status.

- **Request**: None
- **Response Model**: `HealthResponse`

```json
{
  "status": "healthy",
  "version": "0.1.0",
  "uptime_seconds": 45.2,
  "timestamp": "2026-11-16T07:45:00.000Z",
  "environment": "development",
  "is_loopback": true
}
```

#### `GET /api/v1/ready`

Returns whether the API service is fully initialized and ready to receive requests.

- **Request**: None
- **Response Model**: `ReadinessResponse`

```json
{
  "ready": true,
  "status": "ready",
  "checks": {
    "api_router": true,
    "config_loaded": true,
    "data_dir_accessible": true
  },
  "timestamp": "2026-11-16T07:45:00.000Z"
}
```

#### `GET /api/v1/version`

Returns formal application version, API version prefix, runtime Python version, and host OS platform.

- **Request**: None
- **Response Model**: `VersionResponse`

```json
{
  "app_name": "AUTONOM API",
  "version": "0.1.0",
  "api_version": "v1",
  "python_version": "3.12.13",
  "platform": "win32"
}
```

#### `GET /api/system`

Returns real-time hardware telemetry and OS metrics.

- **Request**: None
- **Response**:

```json
{
  "os": "Windows 11",
  "platform": "win32",
  "python_version": "3.11.15",
  "cpu_usage_percent": 12.4,
  "memory": {
    "total_mb": 32678,
    "available_mb": 18450,
    "process_rss_mb": 84.2
  },
  "monitors": [
    {
      "index": 0,
      "width": 1920,
      "height": 1080,
      "scale_factor": 1.0,
      "is_primary": true
    }
  ]
}
```

### 1.2 Task Execution & Worker Management (Stage 03)

#### `GET /api/v1/system/status`

Returns real-time backend service status, worker pool utilization, task queue counts, and uptime.

#### `GET /api/v1/system/capabilities`

Returns supported task handler types (`compute.echo`, `test.sleep_progress`), concurrency bounds, and queue capacities.

#### `GET /api/v1/workers`

Returns real-time status of all asynchronous worker coroutines, including active tasks and processed task totals.

#### `POST /api/v1/tasks`

Creates and enqueues a new background task for execution.

- **Request**: `TaskCreateRequest` (`task_type`, `payload`, `priority`, `timeout_seconds`, `correlation_id`)
- **Response**: `TaskResponse` (`task_id`, `state`, `progress`, `created_at`)

#### `GET /api/v1/tasks`

Lists all active and recently executed tasks.

#### `GET /api/v1/tasks/{task_id}`

Returns the current execution state and progress of a specific task.

#### `GET /api/v1/tasks/{task_id}/result`

Returns the final output or error for a completed, failed, or cancelled task.

#### `POST /api/v1/tasks/{task_id}/cancel`

Requests cooperative cancellation of a queued or running task.

#### `GET /api/v1/events/stream`

Server-Sent Events (SSE) streaming endpoint delivering live system, worker, and task events.

#### `GET /api/v1/events/recent`

Returns diagnostic event history from the in-memory ring buffer (up to 200 events).

### 1.3 Agent Swarm Management

#### `GET /api/agents`

Returns the status of all registered agents in the swarm.

- **Request**: None
- **Response**:

```json
{
  "agents": [
    {
      "id": "coordinator-01",
      "name": "Lead Coordinator",
      "role": "Orchestrator",
      "status": "idle",
      "current_task": null,
      "tasks_completed": 0,
      "model": "gpt-4o"
    },
    {
      "id": "scout-01",
      "name": "Job Scout",
      "role": "Discovery",
      "status": "idle",
      "current_task": null,
      "tasks_completed": 0,
      "model": "gpt-4o-mini"
    },
    {
      "id": "tailor-01",
      "name": "Resume Tailor",
      "role": "Document Generation",
      "status": "idle",
      "current_task": null,
      "tasks_completed": 0,
      "model": "claude-3-5-sonnet"
    },
    {
      "id": "submitter-01",
      "name": "Application Submitter",
      "role": "Computer Interaction",
      "status": "idle",
      "current_task": null,
      "tasks_completed": 0,
      "model": "claude-3-5-sonnet"
    }
  ],
  "total_active_tasks": 0
}
```

#### `POST /api/agents/{agent_id}/dispatch`

Dispatches a new task to an agent.

- **Request**:

```json
{
  "task_type": "job_search",
  "parameters": {
    "keywords": ["Principal Software Engineer", "Full Stack"],
    "location": "Remote",
    "min_salary": 180000
  },
  "priority": "normal"
}
```

- **Response**:

```json
{
  "task_id": "tsk_018f92a3",
  "status": "queued",
  "assigned_agent": "scout-01",
  "created_at": "2026-11-16T07:30:00Z"
}
```

### 1.3 Job Management

#### `GET /api/jobs`

Retrieves aggregated job postings with pagination and filters.

- **Parameters**: `query` (string), `platform` (string), `min_match` (float), `limit` (int), `offset` (int)
- **Response**:

```json
{
  "total": 0,
  "jobs": [],
  "page": 1,
  "limit": 20
}
```

### 1.4 Autonomy Governance

#### `GET /api/governance/approvals`

Lists pending human-in-the-loop approvals.

- **Response**:

```json
{
  "pending_approvals": []
}
```

#### `POST /api/governance/approvals/{approval_id}`

Submits user decision for a pending approval.

- **Request**:

```json
{
  "decision": "approved",
  "comments": "Proceed with Greenhouse submission",
  "advance_grant_hours": 0
}
```

### 1.5 Storage, Settings & Secure Credentials (Stage 04)

#### `GET /api/v1/storage/status`

Returns database file size, WAL size, artifacts size, backup counts, and free disk space.

- **Auth**: Required
- **Response**: `StorageStatus`

#### `GET /api/v1/storage/health`

Executes SQLite `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.

- **Auth**: Required
- **Response**: `StorageHealth`

#### `POST /api/v1/storage/backups`

Creates an online atomic snapshot using SQLite backup API and generates SHA-256 manifest.

- **Auth**: Required
- **Response**: `BackupManifest` (201 Created)

#### `GET /api/v1/storage/backups`

Returns all available database backups, newest first.

- **Auth**: Required
- **Response**: `BackupManifest[]`

#### `POST /api/v1/storage/restore`

Restores database from specified backup with pre-restore safety snapshot and post-restore integrity check.

- **Auth**: Required
- **Request**: `{"filename": "backup_*.db", "confirm": true}`
- **Response**: `RestoreResponse`

#### `GET /api/v1/tasks/{task_id}/history`

Returns durable event history for a task from the SQLite `task_events` audit table.

- **Auth**: Required
- **Response**: `TaskEventRecord[]`

#### `GET /api/v1/settings` & `PATCH /api/v1/settings/{key}`

Retrieves and updates application settings.

- **Auth**: Required

#### `POST /api/v1/profiles` & `GET /api/v1/profiles`

Creates applicant profile with encrypted contact info (DPAPI) and lists profiles.

- **Auth**: Required

#### `GET /api/v1/integrations/credentials/status`

Lists configured credential providers with secrets masked (`is_configured: true`).

- **Auth**: Required

#### `POST /api/v1/integrations/credentials`

Stores integration credential encrypted at rest via DPAPI and AES-256-GCM.

- **Auth**: Required

---

## 2. Real-Time WebSocket Streaming (`/ws/events`)

The frontend establishes a persistent WebSocket connection to receive real-time telemetry, agent thinking steps, and notifications.

### 2.1 Event Schema

Every event sent across `/ws/events` adheres to the following envelope:

```json
{
  "event_id": "evt_98127391",
  "timestamp": "2026-11-16T07:30:00.123Z",
  "type": "AGENT_STEP | TOOL_CALL | TELEMETRY | APPROVAL_REQUEST | NOTIFICATION",
  "agent_id": "scout-01",
  "payload": {}
}
```

---

## 3. Tauri Native IPC Commands

The Tauri frontend communicates directly with the Rust native layer via `invoke()`:

| Command                     | Arguments                           | Return Type                            | Description                                                                                                 |
| :-------------------------- | :---------------------------------- | :------------------------------------- | :---------------------------------------------------------------------------------------------------------- |
| `get_app_info`              | None                                | `AppInfo`                              | Returns validated application name, version, Tauri version, OS, and CPU architecture.                       |
| `get_desktop_status`        | None                                | `DesktopStatus`                        | Returns application metadata, active task counter, and current desktop settings.                            |
| `open_artifact_location`    | `relative_or_absolute: string`      | `Result<bool, string>`                 | Opens an application folder in Windows Explorer with directory traversal protection.                        |
| `test_notification`         | `title?: string, body?: string`     | `Result<bool, string>`                 | Dispatches native Windows 11 Action Center toast notification via `tauri-plugin-notification`.              |
| `get_backend_status`        | None                                | `BackendProcessStatus`                 | Queries supervisor state machine (`Ready`, `Restarting`, etc.), PID, port, uptime, and crash restart count. |
| `restart_backend`           | None                                | `Result<BackendProcessStatus, string>` | Triggers supervisor child process termination, backoff reset, and fresh spawn.                              |
| `get_window_preferences`    | None                                | `DesktopSettings`                      | Retrieves persistent preferences from `%LOCALAPPDATA%\AUTONOM\config\desktop_settings.json`.                |
| `set_window_preferences`    | `payload: UpdatePreferencesPayload` | `Result<DesktopSettings, string>`      | Updates preferences (close-to-tray, start-at-login, notifications, window bounds).                          |
| `save_current_window_state` | None                                | `Result<(), string>`                   | Queries active window position and size, clamping coordinates and persisting to disk.                       |

---

## 4. Command Center Dashboard Endpoints (Stage 08)

Authenticated HTTP endpoints under `/api/v1/dashboard/`:

| Method | Endpoint                          | Description                                                                                                                                              |
| :----- | :-------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`  | `/api/v1/dashboard/overview`      | Returns system status, uptime, task summaries, agent operation statuses, recruitment pipeline histogram, worker pool capacity, and pending action items. |
| `GET`  | `/api/v1/dashboard/task-trends`   | Returns task creation, completion, and failure counts bucketed by time (`today`, `7d`, `30d`) with derived success rates.                                |
| `GET`  | `/api/v1/dashboard/activity`      | Returns recent durable task state transition events recorded in the SQLite audit ledger.                                                                 |
| `GET`  | `/api/v1/tasks/{task_id}/history` | Returns state transition history for a specific task.                                                                                                    |
| `POST` | `/api/v1/tasks/{task_id}/cancel`  | Cooperatively cancels a queued or executing background task.                                                                                             |

---

## 7. AI Model Gateway Endpoints (Stage 11)

Authenticated HTTP endpoints under `/api/v1/ai/`:

| Method  | Endpoint                             | Description                                                                                               |
| :------ | :----------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `GET`   | `/api/v1/ai/providers`               | Lists discovered and configured inference providers (Ollama, OpenAI, custom).                           |
| `GET`   | `/api/v1/ai/providers/{id}/health`   | Probes health status and round-trip network/loopback latency for a specific provider.                     |
| `GET`   | `/api/v1/ai/models`                  | Returns catalog of all discovered local and cloud models across providers.                               |
| `GET`   | `/api/v1/ai/models/{p}/{m}`          | Retrieves detailed specification, context window, capabilities, and pricing for a model.                  |
| `POST`  | `/api/v1/ai/models/refresh`          | Forces live rediscovery of models from local Ollama tags and configured cloud endpoints.                  |
| `POST`  | `/api/v1/ai/models/local/load`       | Pre-loads a local quantized model into GPU VRAM (unloads any currently active model first).               |
| `POST`  | `/api/v1/ai/models/local/unload`     | Releases loaded model weights from GPU VRAM via `keep_alive=0`.                                           |
| `POST`  | `/api/v1/ai/requests`                | Executes synchronous inference request with schema validation and token accounting.                       |
| `POST`  | `/api/v1/ai/chat/stream`             | Server-Sent Events (SSE) token streaming endpoint delivering real-time deltas and usage stats.           |
| `POST`  | `/api/v1/ai/requests/{id}/cancel`    | Cooperatively interrupts an in-flight inference request using its cancellation token.                     |
| `POST`  | `/api/v1/ai/route/preview`           | Simulates intelligent model routing and returns an explainable decision without executing inference.      |
| `GET`   | `/api/v1/ai/resources`               | Queries direct NVML GPU memory telemetry and host system RAM allocation.                                 |
| `GET`   | `/api/v1/ai/usage`                   | Returns aggregated inference metrics, token volume, local/cloud ratio, and financial cost attribution.     |
| `GET`   | `/api/v1/ai/requests`                | Returns paginated audit logs of past inference requests with token counts, costs, and routing rules.      |
| `GET`   | `/api/v1/ai/routing/preferences`     | Retrieves user-configured model preferences for all 16 specialization categories.                         |
| `PATCH` | `/api/v1/ai/routing/preferences`     | Updates model preferences or local-only restrictions for a specialization category in SQLite.             |

---

## 8. Multi-Agent Orchestration Endpoints (Stage 12)

Authenticated HTTP endpoints under `/api/v1/orchestration/`:

| Method  | Endpoint                                             | Description                                                                                               |
| :------ | :--------------------------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `POST`  | `/api/v1/orchestration/workflows`                   | Creates a new workflow, decomposes user goal into a validated DAG plan, and initializes steps in SQLite.  |
| `GET`   | `/api/v1/orchestration/workflows`                   | Lists workflows with optional status filtering (`status`), limit, and offset pagination.                 |
| `GET`   | `/api/v1/orchestration/workflows/{id}`              | Retrieves comprehensive workflow status including active plan, step statuses, outputs, and metrics.       |
| `POST`  | `/api/v1/orchestration/workflows/{id}/start`        | Triggers execution of the active plan (supports `background=true|false`).                                 |
| `POST`  | `/api/v1/orchestration/workflows/{id}/pause`        | Pauses an active workflow run at stage boundary.                                                          |
| `POST`  | `/api/v1/orchestration/workflows/{id}/resume`        | Resumes execution of a paused workflow.                                                                   |
| `POST`  | `/api/v1/orchestration/workflows/{id}/cancel`        | Cancels an active or queued workflow.                                                                     |
| `POST`  | `/api/v1/orchestration/workflows/{id}/replan`        | Dynamically replans a workflow, versioning the DAG and preserving completed step outputs.                 |
| `GET`   | `/api/v1/orchestration/workflows/{id}/dag`           | Returns DAG visualization metadata (steps, dependencies, stages, topological order).                      |
| `GET`   | `/api/v1/orchestration/workflows/{id}/executions`    | Returns agent execution trace logs with duration and status for a workflow.                               |
| `GET`   | `/api/v1/orchestration/workflows/{id}/messages`      | Returns typed inter-agent message logs from the audit ledger.                                             |
| `GET`   | `/api/v1/orchestration/workflows/{id}/verifications` | Returns verification audit evidence records (Pass/Fail/NeedsReview).                                      |
| `GET`   | `/api/v1/orchestration/workflows/{id}/recoveries`    | Returns failure recovery attempts and remediation records.                                                |
| `GET`   | `/api/v1/orchestration/agents`                      | Lists all registered autonomous coordination agents and specialist roadmap catalog.                       |
| `GET`   | `/api/v1/orchestration/capabilities`                | Lists registered capabilities with typed input/output schemas and verification policies.                  |
| `GET`   | `/api/v1/orchestration/stats`                       | Retrieves aggregate workflow execution statistics and completion rates.                                   |

---

## 9. Specialist Agent Framework Endpoints (Stage 13)

Authenticated HTTP endpoints under `/api/v1/agents/`:

| Method  | Endpoint                             | Description                                                                                               |
| :------ | :----------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `GET`   | `/api/v1/agents`                     | Lists all registered agents with manifest summaries, categories, availability states, and counts.        |
| `GET`   | `/api/v1/agents/capabilities`        | Lists all 32 registered capabilities across domains with descriptions, schemas, and provider types.       |
| `GET`   | `/api/v1/agents/{id}`                | Returns the full `AgentManifest` for an agent (model profiles, context policies, limits, capabilities).   |
| `GET`   | `/api/v1/agents/{id}/capabilities`   | Returns the detailed capability objects assigned to this agent.                                           |
| `GET`   | `/api/v1/agents/{id}/status`         | Returns runtime status (`operational`, `limited`, `planned`), active state, assignment counts, and stats. |
| `GET`   | `/api/v1/agents/{id}/executions`     | Returns historical execution records with durations, token estimates, and error traces.                  |
| `GET`   | `/api/v1/agents/{id}/configuration`  | Returns persistent configuration overrides from SQLite `agent_configurations`.                            |
| `PATCH` | `/api/v1/agents/{id}/configuration`  | Dynamically updates agent configuration (is_active, temperature, token limits, timeouts) at runtime.      |
| `POST`  | `/api/v1/agents/{id}/test`           | Executes a non-destructive diagnostic check on the agent, testing manifest, capabilities, and readiness. |

---

## 10. Stage 35 Application Tracking & Recruitment Analytics Endpoints (`/api/v1/application-tracking/*`)

45 authenticated paths implemented in [application_tracking.py](file:///e:/proooo/AUTO%20JOB/services/api/app/api/v1/endpoints/application_tracking.py) (see [APPLICATION_TRACKING_API.md](file:///e:/proooo/AUTO%20JOB/docs/APPLICATION_TRACKING_API.md)):
- Overview & Records (`GET /overview`, `GET/POST /records`, `GET /records/{id}`, `PATCH /records/{id}/status`, `POST /records/sync-stage34`, `POST /records/{id}/corrections`, `POST /records/{id}/resolve-conflict`, `POST /records/{id}/rebuild-projection`)
- Portals & Downstream Boundary Contracts (`POST /portals/check`, `POST /integrations/stage36-email-intake`, `GET /records/{id}/downstream-contracts`)
- Lifecycle & Operations (`POST /records/{id}/responses|assessments|interviews|offers|withdraw|notes|tags|follow-up|reminders`, `POST /imports/preview`, `POST /imports/{batch_id}/confirm`, `POST /duplicates/scan`, `POST /duplicates/{rel_id}/resolve`, `POST /canonical-jobs/merge-sync|split-sync|posting-status-sync`)
- Analytics, Settings & Recovery (`GET /analytics/funnel|cohorts|dimension/{dimension}|agent-productivity|aging|export`, `GET/PUT /settings`, `GET /diagnostics`, `POST /recover`)


---

## 7. AI Model Gateway Endpoints (Stage 11)

Authenticated HTTP endpoints under `/api/v1/ai/`:

| Method  | Endpoint                             | Description                                                                                               |
| :------ | :----------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `GET`   | `/api/v1/ai/providers`               | Lists discovered and configured inference providers (Ollama, OpenAI, custom).                           |
| `GET`   | `/api/v1/ai/providers/{id}/health`   | Probes health status and round-trip network/loopback latency for a specific provider.                     |
| `GET`   | `/api/v1/ai/models`                  | Returns catalog of all discovered local and cloud models across providers.                               |
| `GET`   | `/api/v1/ai/models/{p}/{m}`          | Retrieves detailed specification, context window, capabilities, and pricing for a model.                  |
| `POST`  | `/api/v1/ai/models/refresh`          | Forces live rediscovery of models from local Ollama tags and configured cloud endpoints.                  |
| `POST`  | `/api/v1/ai/models/local/load`       | Pre-loads a local quantized model into GPU VRAM (unloads any currently active model first).               |
| `POST`  | `/api/v1/ai/models/local/unload`     | Releases loaded model weights from GPU VRAM via `keep_alive=0`.                                           |
| `POST`  | `/api/v1/ai/requests`                | Executes synchronous inference request with schema validation and token accounting.                       |
| `POST`  | `/api/v1/ai/chat/stream`             | Server-Sent Events (SSE) token streaming endpoint delivering real-time deltas and usage stats.           |
| `POST`  | `/api/v1/ai/requests/{id}/cancel`    | Cooperatively interrupts an in-flight inference request using its cancellation token.                     |
| `POST`  | `/api/v1/ai/route/preview`           | Simulates intelligent model routing and returns an explainable decision without executing inference.      |
| `GET`   | `/api/v1/ai/resources`               | Queries direct NVML GPU memory telemetry and host system RAM allocation.                                 |
| `GET`   | `/api/v1/ai/usage`                   | Returns aggregated inference metrics, token volume, local/cloud ratio, and financial cost attribution.     |
| `GET`   | `/api/v1/ai/requests`                | Returns paginated audit logs of past inference requests with token counts, costs, and routing rules.      |
| `GET`   | `/api/v1/ai/routing/preferences`     | Retrieves user-configured model preferences for all 16 specialization categories.                         |
| `PATCH` | `/api/v1/ai/routing/preferences`     | Updates model preferences or local-only restrictions for a specialization category in SQLite.             |

---

## 8. Multi-Agent Orchestration Endpoints (Stage 12)

Authenticated HTTP endpoints under `/api/v1/orchestration/`:

| Method  | Endpoint                                             | Description                                                                                               |
| :------ | :--------------------------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `POST`  | `/api/v1/orchestration/workflows`                   | Creates a new workflow, decomposes user goal into a validated DAG plan, and initializes steps in SQLite.  |
| `GET`   | `/api/v1/orchestration/workflows`                   | Lists workflows with optional status filtering (`status`), limit, and offset pagination.                 |
| `GET`   | `/api/v1/orchestration/workflows/{id}`              | Retrieves comprehensive workflow status including active plan, step statuses, outputs, and metrics.       |
| `POST`  | `/api/v1/orchestration/workflows/{id}/start`        | Triggers execution of the active plan (supports `background=true|false`).                                 |
| `POST`  | `/api/v1/orchestration/workflows/{id}/pause`        | Pauses an active workflow run at stage boundary.                                                          |
| `POST`  | `/api/v1/orchestration/workflows/{id}/resume`        | Resumes execution of a paused workflow.                                                                   |
| `POST`  | `/api/v1/orchestration/workflows/{id}/cancel`        | Cancels an active or queued workflow.                                                                     |
| `POST`  | `/api/v1/orchestration/workflows/{id}/replan`        | Dynamically replans a workflow, versioning the DAG and preserving completed step outputs.                 |
| `GET`   | `/api/v1/orchestration/workflows/{id}/dag`           | Returns DAG visualization metadata (steps, dependencies, stages, topological order).                      |
| `GET`   | `/api/v1/orchestration/workflows/{id}/executions`    | Returns agent execution trace logs with duration and status for a workflow.                               |
| `GET`   | `/api/v1/orchestration/workflows/{id}/messages`      | Returns typed inter-agent message logs from the audit ledger.                                             |
| `GET`   | `/api/v1/orchestration/workflows/{id}/verifications` | Returns verification audit evidence records (Pass/Fail/NeedsReview).                                      |
| `GET`   | `/api/v1/orchestration/workflows/{id}/recoveries`    | Returns failure recovery attempts and remediation records.                                                |
| `GET`   | `/api/v1/orchestration/agents`                      | Lists all registered autonomous coordination agents and specialist roadmap catalog.                       |
| `GET`   | `/api/v1/orchestration/capabilities`                | Lists registered capabilities with typed input/output schemas and verification policies.                  |
| `GET`   | `/api/v1/orchestration/stats`                       | Retrieves aggregate workflow execution statistics and completion rates.                                   |

---

## 9. Specialist Agent Framework Endpoints (Stage 13)

Authenticated HTTP endpoints under `/api/v1/agents/`:

| Method  | Endpoint                             | Description                                                                                               |
| :------ | :----------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| `GET`   | `/api/v1/agents`                     | Lists all registered agents with manifest summaries, categories, availability states, and counts.        |
| `GET`   | `/api/v1/agents/capabilities`        | Lists all 32 registered capabilities across domains with descriptions, schemas, and provider types.       |
| `GET`   | `/api/v1/agents/{id}`                | Returns the full `AgentManifest` for an agent (model profiles, context policies, limits, capabilities).   |
| `GET`   | `/api/v1/agents/{id}/capabilities`   | Returns the detailed capability objects assigned to this agent.                                           |
| `GET`   | `/api/v1/agents/{id}/status`         | Returns runtime status (`operational`, `limited`, `planned`), active state, assignment counts, and stats. |
| `GET`   | `/api/v1/agents/{id}/executions`     | Returns historical execution records with durations, token estimates, and error traces.                  |
| `GET`   | `/api/v1/agents/{id}/configuration`  | Returns persistent configuration overrides from SQLite `agent_configurations`.                            |
| `PATCH` | `/api/v1/agents/{id}/configuration`  | Dynamically updates agent configuration (is_active, temperature, token limits, timeouts) at runtime.      |
| `POST`  | `/api/v1/agents/{id}/test`           | Executes a non-destructive diagnostic check on the agent, testing manifest, capabilities, and readiness. |

---

## 10. Stage 35 Application Tracking & Recruitment Analytics Endpoints (`/api/v1/application-tracking/*`)

45 authenticated paths implemented in [application_tracking.py](file:///e:/proooo/AUTO%20JOB/services/api/app/api/v1/endpoints/application_tracking.py) (see [APPLICATION_TRACKING_API.md](file:///e:/proooo/AUTO%20JOB/docs/APPLICATION_TRACKING_API.md)):
- Overview & Records (`GET /overview`, `GET/POST /records`, `GET /records/{id}`, `PATCH /records/{id}/status`, `POST /records/sync-stage34`, `POST /records/{id}/corrections`, `POST /records/{id}/resolve-conflict`, `POST /records/{id}/rebuild-projection`)
- Portals & Downstream Boundary Contracts (`POST /portals/check`, `POST /integrations/stage36-email-intake`, `GET /records/{id}/downstream-contracts`)
- Lifecycle & Operations (`POST /records/{id}/responses|assessments|interviews|offers|withdraw|notes|tags|follow-up|reminders`, `POST /imports/preview`, `POST /imports/{batch_id}/confirm`, `POST /duplicates/scan`, `POST /duplicates/{rel_id}/resolve`, `POST /canonical-jobs/merge-sync|split-sync|posting-status-sync`)
- Analytics, Settings & Recovery (`GET /analytics/funnel|cohorts|dimension/{dimension}|agent-productivity|aging|export`, `GET/PUT /settings`, `GET /diagnostics`, `POST /recover`)

