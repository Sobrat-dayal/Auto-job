# Application Preparation Security & Privacy (Stage 31)

## 1. Security Invariants

1. **ZERO SUBMISSION**: Stage 31 cannot submit job applications to external employers or confirm submissions.
2. **PROMPT INJECTION RESISTANCE**: Malicious commands embedded in job descriptions cannot override workflow DAGs, bypass Stage 25 policies, or grant permissions.
3. **CROSS-PROFILE ISOLATION**: All API queries and database operations filter strictly by `owner_id` or `applicant_profile_id`.
4. **DESTINATION VALIDATION**: Prohibits `file://`, `javascript:`, `data:`, `localhost`, and unverified redirect destinations.
5. **DATA MINIMIZATION**: Dossiers contain only scoped attributes necessary for application evaluation.
