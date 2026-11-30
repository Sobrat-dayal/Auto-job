# Application Form Resilient Locator Strategy & Validation

## 1. Locator Engine (`FieldLocatorEngine`)

Implemented in [locators.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/fields/locators.py) and persisted in `ApplicationFormLocatorModel`. Each form field maintains an ordered multi-locator fallback chain designed for Playwright execution in Stage 33 without brittle reliance on volatile styling classes or pixel coordinates.

## 2. Locator Priority Hierarchy (`LocatorStrategy`)

1. `DATA_TESTID` (`[data-testid="..."]`, `[data-qa="..."]`, `[data-automation-id="..."]`)
2. `DOM_ID` (`#element-id`)
3. `ARIA_ROLE_NAME` (`role=<role>[name="..."]`)
4. `LABEL_FOR` / `LABEL_ASSOCIATION`
5. `NAME_ATTRIBUTE` (`[name="..."]`)
6. `CSS_PATH` (fallback structural selector)
7. `XPATH` (when iframe/shadow boundaries require structural traversal)
8. `VISUAL_BBOX_HINT` (non-primary advisory visual bounding box; subject to viewport invalidation)

## 3. Live Locator Validation & Staleness Detection (`LocatorValidationState`)

`validate_locators_against_page` evaluates each locator against live Playwright DOM state without modifying element values:
- `VALID`: Resolves cleanly (`count() == 1`).
- `STALE`: Matches `0` elements (`is_stale = True`), triggered when an employer ATS updates element IDs/structure across `Version A` -> `Version B`.
- `AMBIGUOUS`: Matches `> 1` elements (`count() > 1`), preventing Stage 33 from targeting an ambiguous element silently.
- `UNVERIFIED`: Not yet tested or cross-origin restricted.
