# Application Preflight Engine (Stage 31)

## 1. Overview

The **Application Preflight Engine** executes 14 deterministic validation checks before dossier generation begins. It prevents wasted local compute and verifies that the vacancy and applicant data satisfy all requirements and policies.

## 2. The 14 Deterministic Checks

| # | Check Name | Target Domain | Blocking Condition |
|---|---|---|---|
| 1 | `applicant_identity` | Stage 21 Profile | Missing contact email or name |
| 2 | `job_identity` | Stage 27 Canonical Job | Non-existent or unresolved job |
| 3 | `job_availability` | Stage 27/30 Status | Confirmed closed, expired, or archived |
| 4 | `career_policy` | Stage 25 Policy | Employer blocklist or strict allowlist violation |
| 5 | `eligibility_consistency` | Stage 29 Matching | Match evaluation failed mandatory hard qualification |
| 6 | `duplicate_risk` | Historical applications | Already applied or candidate duplicate vacancy |
| 7 | `required_documents` | Stage 23/24 Artifacts | Mandatory resume or cover letter missing on disk |
| 8 | `answer_readiness` | Stage 24 Questionnaire | Required factual facts missing from profile |
| 9 | `sensitive_questions` | Legal/Work Auth | Unresolved visa status or attestation |
| 10 | `destination_validation` | URL / Provider | Non-HTTPS, loopback IP, or malicious URI scheme |
| 11 | `preparation_capabilities` | Stage 13 Specialist Agents | Required agent capability disabled or missing |
| 12 | `authorization_scope` | Stage 14 Grants | Operation outside active standing grant scope |
| 13 | `resource_budget` | Concurrency controller | Exceeded active preparation slot quota |
| 14 | `required_review_detection` | Human-in-the-loop | Unapproved sensitive claim detected |

## 3. Destination Security Safeguards

- Prohibits unsafe URI schemes: `file://`, `ftp://`, `data:`, `javascript:`, `blob:`.
- Prohibits private networks and loopback hosts: `localhost`, `127.0.0.1`, `0.0.0.0`, `::1`.
- Cross-references known ATS domains: Greenhouse, Lever, Workday, Ashby, Taleo, iCIMS, SmartRecruiters.
