# AUTONOM — Stage 34 Controlled Single-Dispatch Submission Execution

Implemented in `services/api/app/recruitment/applications/submission/execution/`:
- `adapter.py` (`ProviderSubmissionAdapter`):
  - Honors Stage 26 connectors (`greenhouse`, `lever`, `ashby`, `usajobs`) strictly as job listing discovery sources rather than inventing undocumented APIs.
  - Supports documented official REST endpoints (`preferred_method == "official_provider_api"`) with optional `Idempotency-Key` headers when explicitly supported by the provider.
- `executor.py` (`ControlledSubmissionExecutor`):
  - **Write-Ahead Commit First**: Creates `ApplicationSubmissionAttemptModel` + `ApplicationSubmissionSideEffectModel` (`not_dispatched`) and commits checkpoint before interacting with external submit controls.
  - **Origin & `<form action>` Lock**: Aborts with `DestinationMismatchError` before dispatch if live URL origin OR any `<form action="...">` URL resolves outside `intent.portal_origin`.
  - **No Bypass on Auth/Anti-Bot**: Detects CAPTCHA, MFA, login walls, or HTTP 403 via `form_browser_session_manager` and halts cleanly without bypassing (`AUTHENTICATION_REQUIRED` / `ACCESS_REJECTED`).
  - **Unique Submit Control & Single Click**: Requires count `== 1` visible final submit control, updates `dispatch_state = dispatched_awaiting_outcome` + commits before issuing ONE single `BrowserActionType.CLICK` (no blind retries or double-clicks).
  - **Timeout / Crash / HTTP 429 Handling**: Separates `timed_out_before_dispatch` (`DEFINITIVELY_NOT_SUBMITTED`), `timed_out_after_dispatch` (`OUTCOME_UNKNOWN`), `crashed_after_click` (`OUTCOME_UNKNOWN`), and HTTP 429 (`ProviderRateLimitError` + cooldown timer).
