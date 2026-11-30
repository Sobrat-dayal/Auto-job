# Stage 33 — Multi-Step Navigation & Autosave Safeguards

## 1. Authorized Intermediate Step Execution (`MultiStepNavigationController`)

Implemented in `services/api/app/recruitment/applications/completion/execution/navigation.py`.
After completing and validating all visible non-submission controls on the active step (`val_errs == []`), `evaluate_and_execute_step_advance` inspects forward navigation buttons:
1. **Final Submission Hard Stop**: Controls matching `is_submission_control` or `SubmissionBoundaryGuard.SUBMIT_TEXT_RE` are logged as `blocked_boundary` and halted immediately.
2. **Ambiguous Continue Guard**: Controls like `Continue`, `Proceed`, or `Save & Continue` without explicit intermediate step markers (`data-next-step`, `data-step-next`, non-terminal observed next step) or flagged with `data-ambiguous-submit` / `data-may-submit` are blocked cleanly (`is_ambiguous_boundary=True`, `blocked_by_guard=True`) and escalated for user confirmation.
3. **Autosave / Remote Draft Mutation Gate**: Buttons triggering remote autosave (`Save & Continue`, or portals flagged `snapshot.autosave_detected`) require an active `application.form.save_draft` grant (`allow_draft_save=True`).
4. **Live Reinspection After Step Advance**: Clicking a verified intermediate `Next Step` / `Review` button records an `ApplicationCompletionNavigationActionModel(outcome="navigated")` entry and invokes `DynamicFormReinspector.reinspect_with_stage32` on the newly active DOM step.
5. **Auth & Challenge Pauses**: Encountering login/MFA/CAPTCHA/Turnstile portals transitions to `WAITING_FOR_AUTHENTICATION` cleanly without bypass.
