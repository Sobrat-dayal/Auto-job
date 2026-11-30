# Hybrid DOM, Accessibility & Visual Observation Reconciliation

## 1. Architecture (`HybridObservationReconciler`)

Implemented in [hybrid_reconciler.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/observation/hybrid_reconciler.py). Stage 32 combines three independent observation modalities—structural DOM (`DOMFormInspector`), Accessibility Tree (`AccessibilityFormInspector`), and Visual OCR (`VisualFormInspector`)—into unified `ApplicationFormFieldModel` records backed by separate `ApplicationFormStructuralEvidenceModel` and `ApplicationFormVisualEvidenceModel` rows.

## 2. Reconciliation Rules

1. **Radio Group Aggregation**: Individual `<input type="radio" name="...">` elements sharing a group `name` within a form are aggregated into a single semantic `RADIO_GROUP` control preserving each radio item's label, value, and required status while prioritizing the `<fieldset><legend>` or ARIA group label as the group question.
2. **DOM <-> AX Pairing**: Pairs each DOM control with its matching accessibility node by stable DOM ID, ARIA accessible name, or role/name signature so accessibility states (`aria-required`, `aria-expanded`) enrich DOM observations.
3. **Visual OCR Spatial Matching**: Matches unlabelled or visually styled DOM elements against nearest OCR text boxes within vertical/horizontal proximity thresholds without overriding authoritative `label[for]` / `aria-labelledby` sources.
4. **Conflict & Agreement Scoring**: Assigns `AgreementStatus` (`FULL_AGREEMENT`, `STRUCTURAL_ONLY`, `VISUAL_ONLY`, `DISAGREEMENT`) based on whether structural and visual observations corroborate the control's visible label, position, and presence. Disagreements trigger lower confidence and enqueue human verification rather than silent assumptions.
