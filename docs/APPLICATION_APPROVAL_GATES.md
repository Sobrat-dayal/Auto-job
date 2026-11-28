# Application Approval Gates & Authorization (Stage 31)

## 1. Overview

The Approval Gate Registry defines explicit decision boundaries where human sign-off is required vs. routine operations covered by Stage 14 standing grants.

## 2. Gate Types

| Gate Type | Automation Allowed? | Mandatory Review Conditions |
|---|---|---|
| `resume_approval` | Yes (if approved version exists) | Newly drafted tailored variants |
| `cover_letter_approval` | Yes (if previously signed off) | Unverified achievement claims |
| `sensitive_decision` | **No** (Always requires human) | Work authorization & legal attestations |
| `employer_policy_exception` | **No** (Always requires human) | Blocklisted or unverified employer |
| `document_upload` | **Disabled** in Stage 31 | Reserved for Stage 33 |
| `final_submission` | **Disabled** in Stage 31 | Reserved for Stage 34 |

## 3. Revocation & Emergency Stop

- When a Stage 14 grant is revoked, affected in-flight local preparation tasks are paused.
- Triggering Emergency Stop (`EmergencyStopController`) immediately blocks all coordinator runs and persists checkpoints.
