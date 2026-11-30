# Stage 33 — Post-Action Readback & Field Verification

## 1. Mandatory DOM & Visual Readback (`FieldVerificationEngine`)

Implemented in `services/api/app/recruitment/applications/completion/verification/field_verifier.py`. No field action marks `FieldActionStatus.VERIFIED` without post-action readback into `ApplicationCompletionFieldVerificationModel`.

## 2. Verification Modes

- **Text / Date / URL / Number Controls**: Reads live Playwright `locator.input_value()` and element visibility/attachment state (`VERIFIED_EXACT`, or `UNEXPECTED_VALUE` on mismatch).
- **Phone Normalization**: Accepts formatting-equivalent phone values (`+1-415-555-0199` vs `(415) 555-0199` / `14155550199` via `VERIFIED_NORMALIZED_EQUIVALENT`).
- **URL Normalization**: Strips trailing slashes cleanly when comparing expected URLs.
- **Dropdowns & Radio Groups**: Reads live selected `<select>` option or checked radio `<input name="..."]:checked` value/label.
- **Checkboxes**: Reads live `locator.is_checked()` boolean state.
- **Visual Fallback Controls**: Combines post-action viewport screenshot capture (`screenshot_visual_readback`) and visibility assertions (`VISUALLY_SUPPORTED`).
- **Sensitive Value Redaction**: Verification logs store redacted previews (`[REDACTED_EMAIL]`, `[REDACTED_SENSITIVE_VALUE]`) and SHA-256 fingerprints rather than raw sensitive strings.
