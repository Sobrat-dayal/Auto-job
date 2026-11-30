# Stage 33 — Approved Screening Question Resolution

## 1. Approved Answer Grounding

Screening and open-ended `textarea` answers are resolved from:
- Stage 32 grounded `FieldMappingSchema` links to Stage 24 approved answers (`approved_answers` / `screening_answers`), or
- Direct normalized question-text lookup in verified approved answer collections when `state`/`status` is `"approved"` or `"ready"`, recorded in `ApplicationCompletionTextAnswerModel`.

## 2. Character-Limit Handling Without Blind Truncation

Before typing any response into a controlled text field or `<textarea>`:
1. `CompletionFieldValueResolver._get_max_length` reads observed `max_length` / `maxlength` validation rules from the Stage 32 field schema.
2. If the primary approved answer exceeds `max_length`, `_find_shorter_approved_variant` checks for an explicit pre-approved `short_variant` fitting within `max_length` (recording `shorter_variant_used=True` and `truncated_detected=False`).
3. If no shorter approved variant fits within `max_length`, Stage 33 refuses blind substring truncation and escalates cleanly to `WAITING_FOR_INFORMATION` for human revision.
