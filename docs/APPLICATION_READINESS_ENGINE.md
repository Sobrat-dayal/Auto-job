# Application Readiness Engine (Stage 31)

## 1. Overview

The **Application Readiness Engine** deterministically assesses whether an application package is complete, compliant, and ready for local preparation.

## 2. 10 Independent Evaluation Categories

1. `applicant_data`: Verified contact, experience, and education information.
2. `job_identity`: Resolved canonical job ID and employer identity.
3. `job_availability`: Active vacancy state verified via Stage 30 monitoring.
4. `eligibility`: Applicant satisfies all mandatory requirements from Stage 28/29.
5. `required_documents`: Approved resume, tailored cover letter, and verified portfolio references.
6. `answer_readiness`: Answers to standard and custom screening questions resolved.
7. `sensitive_decisions`: Legal attestations, visa statements, and disclosures identified.
8. `policy_compliance`: Absence of employer blocks and compliance with compensation rules.
9. `preparation_authorization`: Presence of valid Stage 14 preparation grants.
10. `future_capabilities`: Accurate marking of Stage 32–35 execution capabilities as future/unavailable.

## 3. Core Safety Distinctions

```mermaid
graph LR
    A[Opportunity Suitable<br/>Stage 29] --> B[Preparation Ready<br/>Stage 31]
    B --> C[Action Authorized<br/>Stage 14]
    C --> D[Submission Confirmed<br/>Stage 34 ONLY]
    style D fill:#f88,stroke:#f00,stroke-width:2px
```

> [!IMPORTANT]
> A complete dossier is NOT a submitted application. In Stage 31, `submission_confirmed` is hardcoded to `False`.
