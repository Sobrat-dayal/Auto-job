# Stage 35 Application Tracking REST API Reference

45 authenticated paths exposed under `/api/v1/application-tracking/*` in [application_tracking.py](file:///e:/proooo/AUTO%20JOB/services/api/app/api/v1/endpoints/application_tracking.py) and mounted in [router.py](file:///e:/proooo/AUTO%20JOB/services/api/app/api/v1/router.py):

- Overview & CRUD: `GET /overview`, `GET /records`, `POST /records`, `GET /records/{id}`, `PATCH /records/{id}/status`
- Stage 34 Sync & Projection: `POST /records/sync-stage34`, `POST /records/sync-stage34/{submission_intent_id}`, `POST /records/{id}/corrections`, `POST /records/{id}/resolve-conflict`, `POST /records/{id}/rebuild-projection`
- Portals & Contracts: `POST /portals/check`, `POST /integrations/stage36-email-intake`, `GET /records/{id}/downstream-contracts`
- Outcomes: `POST /records/{id}/responses`, `POST /records/{id}/assessments`, `PATCH /records/{id}/assessments/{aid}`, `POST /records/{id}/interviews`, `PATCH /records/{id}/interviews/{iid}`, `POST /records/{id}/offers`, `POST /records/{id}/offers/{oid}/decide`, `POST /records/{id}/withdraw`, `POST /records/{id}/notes`, `POST /records/{id}/tags`
- Imports, Duplicates & Stage 27: `POST /imports/preview`, `POST /imports/{batch_id}/confirm`, `POST /duplicates/scan`, `GET /duplicates`, `POST /duplicates/{rel_id}/resolve`, `POST /canonical-jobs/merge-sync`, `POST /canonical-jobs/split-sync`, `POST /canonical-jobs/posting-status-sync`
- Attention & Follow-Ups: `GET /attention`, `POST /attention/{item_id}/resolve`, `GET /follow-ups`, `POST /records/{id}/follow-up`, `POST /follow-ups/{fid}/action`, `POST /records/{id}/reminders`
- Analytics, Settings & Diagnostics: `GET /analytics/funnel`, `GET /analytics/cohorts`, `GET /analytics/dimension/{dimension}`, `GET /analytics/agent-productivity`, `GET /analytics/aging`, `GET /analytics/export`, `GET /settings`, `PUT /settings`, `GET /diagnostics`, `POST /recover`
