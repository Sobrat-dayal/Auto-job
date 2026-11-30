# Stage 33 — Side-Effect Classification & Durable Ledger

## 1. Eleven-Class Action Side-Effect Taxonomy (`CompletionSideEffectType`)

Every mutation in Stage 33 is classified before execution inside `planning/side_effects.py`:
- `local_read`, `local_computation`, `browser_local_input`, `browser_state_mutation`
- `possible_remote_autosave`, `confirmed_remote_draft_mutation`, `external_document_upload`
- `legal_attestation`, `consent_action`, `final_submission` *(unconditionally blocked)*, `unknown_external_effect`

## 2. Pre-Action Recording & Duplicate Prevention (`SideEffectLedgerManager`)

Before any browser mutation or multipart upload runs, `reliability/ledger.py` writes an `ApplicationCompletionSideEffectModel` row (`outcome="attempted"`, input SHA-256 fingerprint, authorization reference) and finalizes it to `completed`, `failed`, or `outcome_unknown` after DOM verification.

When a network interruption or upload timeout leaves `outcome="outcome_unknown"`, `assert_safe_to_retry` / `DocumentAttachmentManager` refuse blind duplicate retries until live portal inspection confirms whether the document is already attached or escalates for human reconciliation.
