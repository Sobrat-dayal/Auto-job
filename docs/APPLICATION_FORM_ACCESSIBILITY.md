# Application Form Accessibility Tree Inspection

## 1. Role & ARIA Evidence Extraction (`AccessibilityFormInspector`)

Implemented in [accessibility_inspector.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/observation/accessibility_inspector.py). Collects structured semantic role, accessible name, description, state, and option metadata directly from the live DOM/accessibility tree without relying exclusively on fragile CSS classes.

## 2. Captured Accessibility Signals

- Normalized ARIA roles (`textbox`, `combobox`, `listbox`, `radio`, `radiogroup`, `checkbox`, `button`, `link`).
- Accessible names resolved via `aria-labelledby`, `aria-label`, native associated `<label>`, `<legend>`, and text content.
- Accessibility states: `required` (`aria-required`), `disabled` (`aria-disabled`), `invalid` (`aria-invalid`), `expanded` (`aria-expanded`), `checked` (`aria-checked`).
- Associated description strings (`aria-describedby`) persisted inside `ApplicationFormStructuralEvidenceModel` for auditability and UI inspection.

## 3. Importance for Modern ATS Widgets

Modern ATS portals (Workday, Ashby, Greenhouse React widgets) frequently replace native `<select>` and `<input type="file">` elements with custom `div`/`span` widgets (`role="combobox"`, `aria-haspopup="listbox"`, custom drag-and-drop dropzones). Accessibility attributes enable accurate `ControlType` classification (`COMBOBOX`, `SEARCH_SELECTOR`, `RADIO_GROUP`, `CUSTOM_DROPZONE`) and high-priority Playwright role-based locator synthesis (`get_by_role(role, name=...)`).
