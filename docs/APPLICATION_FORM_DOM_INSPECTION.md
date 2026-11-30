# Application Form DOM Inspection

## 1. Browser DOM Extraction (`DOMFormInspector`)

Implemented in [dom_inspector.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/observation/dom_inspector.py), executed safely inside Playwright's isolated browser page context.

## 2. Extracted Controls & Metadata

The injected read-only DOM walker inspects native and custom form widgets:
- Native controls: `input`, `select`, `textarea`, `button`, `a[href]`.
- ARIA / Custom controls: `[role="combobox"]`, `[role="textbox"]`, `[role="checkbox"]`, `[role="radio"]`, `[role="radiogroup"]`, `[role="button"]`, `[data-dropzone]`, `[data-custom-control]`.
- For each element it captures:
  - Computed bounding box (`rect` `{x, y, width, height}`), visibility (`display`, `visibility`, `opacity`, offset size), `disabled` / `readonly` / `required` / `aria-required` attributes.
  - Priority label candidates: `label[for]`, wrapping `<label>`, `aria-labelledby`, `aria-label`, `fieldset > legend`, `data-question-label`, `placeholder`, `title`, plus `aria-describedby` / `.help-text` hints.
  - Option extraction from `<select>` (`optgroup` aware), ARIA `aria-controls` / `aria-owns` listboxes, and `data-options` JSON attributes.
  - Declarative conditional markers (`data-show-if`, `data-depends-on`, `data-condition`) without misclassifying standard `aria-controls` listbox links as conditional dependencies.
  - Validation attributes (`minlength`, `maxlength`, `pattern`, `min`, `max`, `accept`, `data-max-size`).
  - Autosave signals (`form[data-autosave=true]`, `data-autosave`, save handlers).

## 3. Iframes & Shadow DOM Handling

- **Same-Origin Iframes**: Traversed recursively (`iframe_inventory`) with `accessible: True` and iframe origin recorded on discovered controls.
- **Cross-Origin Iframes**: Detected and logged honestly with `accessible: False` and explicit limitation reason (`Cross-origin iframe inaccessible`). Never bypassed.
- **Open Shadow DOM**: Recursively walks `el.shadowRoot` nodes preserving `shadow_host_chain`.
- **Closed Shadow DOM**: Marked cleanly in `shadow_inventory` (`accessible: False`, `"Closed Shadow DOM (opaque custom widget)"`) and surfaced as an explicit inspection limitation without fabricating internal fields.
