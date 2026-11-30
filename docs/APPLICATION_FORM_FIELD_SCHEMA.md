# Application Form Field Classification, Requiredness & Validation Schema

## 1. Field Schema Contracts (`contracts.py` & `classification.py`)

Each discovered control is stored in `ApplicationFormFieldModel` ([models.py](file:///e:/proooo/AUTO%20JOB/services/api/app/db/models.py)) and classified by `FieldClassifierEngine` ([classification.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/fields/classification.py)).

## 2. Supported Control Types (`ControlType`)

- Text & Structured Inputs: `TEXT_INPUT`, `EMAIL_INPUT`, `PHONE_INPUT`, `URL_INPUT`, `NUMBER_INPUT`, `DATE_INPUT`, `TEXTAREA`, `RICH_TEXT_EDITOR`.
- Choice & Lookup Controls: `SELECT_DROPDOWN`, `MULTI_SELECT`, `COMBOBOX`, `SEARCH_SELECTOR`, `RADIO_GROUP`, `CHECKBOX`, `CHECKBOX_GROUP`, `REPEATING_SECTION`.
- Files & Actions: `FILE_UPLOAD`, `CUSTOM_DROPZONE`, `NAVIGATION_BUTTON`, `SUBMISSION_CONTROL`, `UNKNOWN_CUSTOM_WIDGET`.

## 3. Priority Label Resolution Cascade

`FieldClassifierEngine.resolve_labels` ranks all observed label strings strictly in order:
`native_for` -> `wrapping_label` -> `aria_labelledby` -> `aria_label` -> `legend` -> `data_attribute` -> `title_attr` -> `placeholder` -> `visual_proximity`.
Alternates are stored alongside the primary label in `ApplicationFormFieldLabelModel`.

## 4. Requiredness Classification (`FieldRequiredness`)

- `CONDITIONALLY_REQUIRED`: Control carries active declarative/observed conditional dependencies AND `required`/`aria-required` attributes.
- `EXPLICITLY_REQUIRED`: Control has native `required`, `aria-required="true"`, or AX `required=True`.
- `REQUIRED_BY_OBSERVED_VALIDATION`: Authoritative label ends with `*` or contains `(required)`.
- `EXPLICITLY_OPTIONAL`: Explicitly marked `(optional)` or native control lacking required constraints.
- `UNKNOWN`: Insufficient signal on non-standard custom widgets.

## 5. Validation Rules (`ApplicationFormValidationRuleModel`)

Captures `required`, `min_length`, `max_length`, `pattern`, `min_value`, `max_value`, `allowed_extensions` (`accept`), `max_file_size` (`data-max-size`), and `date_format` constraints alongside normalized `ApplicationFormFieldOptionModel` entries.
