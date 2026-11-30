# Application Portal Registry & Honest Support Classification

## 1. Overview

`PortalRegistry` ([registry.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/portals/registry.py)) maintains persistent `ApplicationPortalModel` and `ApplicationPortalVersionModel` definitions identifying ATS providers by domain patterns and DOM fingerprints while enforcing honest capability boundaries.

## 2. Support Classification (`PortalSupportCategory`)

- `VERIFIED_SUPPORTED`: Public application structures validated cleanly (e.g., `greenhouse`, `lever`, `ashby`, `generic_html`).
- `EXPERIMENTAL_SUPPORTED`: Partially validated enterprise portals requiring live runtime caution or human review (e.g., `smartrecruiters`, `icims`).
- `REQUIRES_AUTHENTICATION`: Account-gated portals (e.g., `workday`) requiring authenticated user sessions before full schema extraction.
- `UNSUPPORTED` / `BLOCKED_BY_POLICY`: Unsupported flows or portals prohibited by employer blocklists/Stage 25 recruitment policies.

## 3. Seeded ATS Adapters

- **`greenhouse`**: `boards.greenhouse.io` / `job-boards.greenhouse.io` (`VERIFIED_SUPPORTED`, `iframe_support=True`).
- **`lever`**: `jobs.lever.co` (`VERIFIED_SUPPORTED`, single-page hosted apply flow).
- **`ashby`**: `jobs.ashbyhq.com` (`VERIFIED_SUPPORTED`, SPA schema detection).
- **`workday`**: `myworkdayjobs.com` (`REQUIRES_AUTHENTICATION`, multi-step wizard + account gate).
- **`icims`**: `icims.com` (`EXPERIMENTAL_SUPPORTED`, cross-origin iframe heavy).
- **`smartrecruiters`**: `jobs.smartrecruiters.com` (`EXPERIMENTAL_SUPPORTED`).
- **`generic_html`**: Fallback adapter (`GENERIC_INSPECTABLE`) reporting honest coverage limitations when dynamic custom frameworks are encountered.

## 4. Portal Authorization Gate (`FormAuthorizationGate`)

Before any URL navigation or HTML fixture inspection in [authorization.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/portals/authorization.py):
1. **Stage 14 Emergency Stop**: Fails closed with `EmergencyStopBlockedError` if the hardware/software killswitch is active.
2. **Cross-Profile Intent Ownership**: Enforces actor ownership of the bound `ApplicationIntentModel`.
3. **Stage 25 Hard Policy Verification**: Checks employer restrictions/policies via `recruitment_policy_service`.
4. **Stage 14 Authorization Engine**: Evaluates `PermissionCategory.READ` for `application.form.inspect_portal`.
