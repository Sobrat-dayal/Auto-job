# Read-Only Portal Status Monitoring (Stage 35)

Implemented in [adapters.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/portals/adapters.py) and [monitoring.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/tracking/portals/monitoring.py).

- Strictly executes HTTP `GET` reads or controlled payload evaluation with zero form interaction or write actions.
- Detects login walls (`401/403` / login HTML), MFA challenges, and CAPTCHAs (`AUTH_REQUIRED`, `MFA_REQUIRED`, `CAPTCHA_REQUIRED`), halting and surfacing `portal_blocked` attention items without bypass attempts.
- Honors HTTP `429` and `Retry-After` cooldowns persisted per adapter in `tracking_source_health`.
- Fails closed whenever Stage 14 Emergency Stop or automation pause is active.
- Dispatches deduplicated Stage 30 alerts/notifications via `RecruitmentAlertEventModel` + `RecruitmentNotificationOutboxModel` with default privacy sanitization.
