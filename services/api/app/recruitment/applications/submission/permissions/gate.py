"""Submission Authorization, Standing Grant Validation, Legal Scope & Emergency Stop Gate (Stage 34)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationCompletionSensitiveApprovalModel,
    ApplicationSubmissionAuditEventModel,
    ApplicationSubmissionAuthorizationLinkModel,
    ApplicationSubmissionIntentModel,
    AuthorizationGrantRecord,
)
from app.events.models import EventType
from app.recruitment.applications.completion.preflight.authorization import (
    completion_authorization_gate,
)
from app.recruitment.applications.submission.contracts import (
    SubmissionAuthorizationMode,
)
from app.recruitment.applications.submission.errors import (
    ApprovalNotFoundError,
    EmergencyStopSubmissionError,
    SubmissionAuthorizationError,
    SubmissionOwnershipError,
)
from app.recruitment.policy.service import recruitment_policy_service
from app.security.authorization.emergency import get_emergency_stop_controller
from app.security.authorization.scopes import matches_resource_scope


class SubmissionAuthorizationGate:
    """Validates Emergency Stop, Stage 25 policies, manual vs bounded standing grants, and sensitive attestations."""

    SUBMISSION_CAPS = {
        "application.submission.execute_authorized",
        "application.submission.*",
        "recruitment_submit_application",
    }

    # Explicit deny list: preparation & form-fill grants NEVER confer final submission authority!
    NON_SUBMISSION_GRANTS = {
        "recruitment.application.prepare",
        "application.form.fill.*",
        "application.form.select.*",
        "application.form.attach.*",
        "application.form.save_draft",
        "application.form.navigate.intermediate",
        "application.form.inspect_portal",
    }

    def assert_emergency_stop_and_mode_clear(
        self,
        mode: SubmissionAuthorizationMode,
    ) -> None:
        ctrl = get_emergency_stop_controller()
        if ctrl.is_emergency_stop_active or recruitment_policy_service.is_emergency_stop_active():
            raise EmergencyStopSubmissionError(
                "Stage 14 Emergency Stop is ACTIVE. All job application submissions are halted immediately."
            )
        if mode == SubmissionAuthorizationMode.EMERGENCY_STOP:
            raise EmergencyStopSubmissionError(
                "Submission intent is in EMERGENCY_STOP mode; new dispatch prohibited."
            )
        if mode == SubmissionAuthorizationMode.SUSPENDED:
            raise SubmissionAuthorizationError(
                "Submission operations are suspended; no final submission allowed."
            )
        if mode == SubmissionAuthorizationMode.PREPARATION_ONLY:
            raise SubmissionAuthorizationError(
                "PREPARATION_ONLY mode active: AUTONOM may prepare forms in Stage 33 but cannot execute final submission."
            )

    def assert_actor_ownership(self, owner_id: str, actor_id: str) -> None:
        if actor_id in ("system", "admin", "supervisor"):
            return
        allowed = {owner_id}
        if owner_id == "default_user":
            allowed.add("autonom-desktop-local")
        if actor_id not in allowed:
            raise SubmissionOwnershipError(
                f"Cross-profile isolation violation: actor '{actor_id}' does not own submission intent owned by '{owner_id}'."
            )

    async def check_live_policy(
        self,
        session: AsyncSession,
        *,
        company_name: str,
        job_data: dict[str, Any],
        strategy_id: Optional[str] = None,
    ) -> None:
        try:
            await completion_authorization_gate.check_live_policy(
                session=session,
                company_name=company_name,
                job_data=job_data,
                strategy_id=strategy_id,
            )
        except Exception as exc:
            raise SubmissionAuthorizationError(str(exc)) from exc

    async def evaluate_submission_authority(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        actor_id: str,
        grant_refs: Optional[list[str]] = None,
        job_category: Optional[str] = None,
        sensitive_statement_hashes: Optional[list[str]] = None,
        require_legal_scope: bool = True,
    ) -> dict[str, Any]:
        """Evaluates standing grant OR explicit per-application approval covering exact scope & legal statements."""
        mode = SubmissionAuthorizationMode(intent.authorization_mode)
        self.assert_emergency_stop_and_mode_clear(mode)

        company = intent.employer_name or ""
        # Check sensitive / legal attestation coverage first so generic apply grants NEVER bypass legal scope
        if require_legal_scope and intent.completion_session_id and sensitive_statement_hashes:
            sa_rows = (
                await session.execute(
                    select(ApplicationCompletionSensitiveApprovalModel).where(
                        ApplicationCompletionSensitiveApprovalModel.session_id == intent.completion_session_id,
                    )
                )
            ).scalars().all()
            approved_hashes = {
                sa.statement_version_hash: sa
                for sa in sa_rows
                if sa.decision == "approved"
            }
            for shash in sensitive_statement_hashes:
                sa = approved_hashes.get(shash)
                if not sa:
                    return {
                        "authorized": False,
                        "requires_explicit_approval": True,
                        "grant_ref": None,
                        "pending_approval_id": None,
                        "reason": (
                            "Unapproved legal attestation or sensitive disclosure encountered; "
                            "generic standing grants never auto-approve legal statements."
                        ),
                    }
                if sa.expires_at:
                    exp = sa.expires_at.replace(tzinfo=UTC) if sa.expires_at.tzinfo is None else sa.expires_at
                    if exp <= datetime.now(UTC):
                        return {
                            "authorized": False,
                            "requires_explicit_approval": True,
                            "grant_ref": None,
                            "pending_approval_id": None,
                            "reason": "Scoped sensitive/legal attestation approval has expired.",
                        }

        # 1. Check explicit per-application approval link (Approval-per-application or exception override)
        links = (
            await session.execute(
                select(ApplicationSubmissionAuthorizationLinkModel).where(
                    ApplicationSubmissionAuthorizationLinkModel.submission_intent_id == intent.id,
                    ApplicationSubmissionAuthorizationLinkModel.is_revoked.is_(False),
                )
            )
        ).scalars().all()
        now = datetime.now(UTC)
        approved_link: Optional[ApplicationSubmissionAuthorizationLinkModel] = None
        pending_link: Optional[ApplicationSubmissionAuthorizationLinkModel] = None
        for lnk in links:
            if lnk.decision == "approved":
                exp = lnk.expires_at.replace(tzinfo=UTC) if (lnk.expires_at and lnk.expires_at.tzinfo is None) else lnk.expires_at
                if exp and exp <= now:
                    continue
                if lnk.portal_origin != intent.portal_origin or lnk.canonical_job_id != intent.canonical_job_id:
                    continue
                approved_link = lnk
                break
            elif lnk.decision == "pending":
                pending_link = lnk

        # In MANUAL_APPROVAL mode, an explicit approved per-application link is strictly required
        if mode == SubmissionAuthorizationMode.MANUAL_APPROVAL:
            if approved_link:
                return {
                    "authorized": True,
                    "requires_explicit_approval": False,
                    "grant_ref": approved_link.grant_ref or f"approval:{approved_link.id}",
                    "grant_scope_summary": f"Per-application explicit approval ({approved_link.id}) for '{company}'",
                    "pending_approval_id": None,
                    "reason": "Explicit per-application submission approval verified.",
                }
            return {
                "authorized": False,
                "requires_explicit_approval": True,
                "grant_ref": None,
                "pending_approval_id": pending_link.id if pending_link else None,
                "reason": "Manual Approval mode requires explicit per-application user approval before submission.",
            }

        # 2. Bounded Autonomous Mode: check valid non-revoked, non-expired standing grant matching exact scope
        grant = await self._find_valid_submission_grant(
            session=session,
            intent=intent,
            actor_id=actor_id,
            grant_refs=grant_refs,
            job_category=job_category,
        )
        if grant:
            return {
                "authorized": True,
                "requires_explicit_approval": False,
                "grant_ref": grant.id,
                "grant_scope_summary": f"Bounded standing grant '{grant.name}' ({grant.id})",
                "pending_approval_id": None,
                "reason": f"Bounded autonomous grant '{grant.name}' authorizes submission for '{company}' at '{intent.portal_origin}'.",
            }

        if approved_link:
            return {
                "authorized": True,
                "requires_explicit_approval": False,
                "grant_ref": approved_link.grant_ref or f"approval:{approved_link.id}",
                "grant_scope_summary": f"Explicit exception approval ({approved_link.id})",
                "pending_approval_id": None,
                "reason": "Authorized via explicit approval record.",
            }

        return {
            "authorized": False,
            "requires_explicit_approval": True,
            "grant_ref": None,
            "pending_approval_id": pending_link.id if pending_link else None,
            "reason": (
                f"No active non-revoked submission grant covers employer '{company}', "
                f"origin '{intent.portal_origin}', and profile '{intent.applicant_profile_id}'."
            ),
        }

    async def _find_valid_submission_grant(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        actor_id: str,
        grant_refs: Optional[list[str]],
        job_category: Optional[str],
    ) -> Optional[AuthorizationGrantRecord]:
        now = datetime.now(UTC)
        rows = (
            await session.execute(
                select(AuthorizationGrantRecord).where(
                    AuthorizationGrantRecord.is_revoked.is_(False)
                )
            )
        ).scalars().all()

        req_scope = {
            "url": intent.approved_destination_url,
            "portal_origin": intent.portal_origin,
            "company": intent.employer_name or "",
            "employer_name": intent.employer_name or "",
            "applicant_profile_id": intent.applicant_profile_id,
            "canonical_job_id": intent.canonical_job_id,
            "intent_id": intent.application_intent_id,
        }

        for g in rows:
            if grant_refs and g.id not in grant_refs and g.workflow_id not in (None, intent.application_intent_id, intent.id):
                continue
            exp = g.valid_until.replace(tzinfo=UTC) if (g.valid_until and g.valid_until.tzinfo is None) else g.valid_until
            if exp and exp <= now:
                continue
            if g.max_uses is not None and g.use_count >= g.max_uses:
                continue
            if g.workflow_id and g.workflow_id not in (intent.application_intent_id, intent.id):
                continue
            if g.subject_id not in ("*", actor_id, "application_agent", "supervisor"):
                continue

            caps = set(g.allowed_capabilities_json or [])
            # Must explicitly authorize final submission (never preparation or form fill grants!)
            if not (caps & self.SUBMISSION_CAPS):
                continue

            rscope = dict(g.resource_scope_json or {})
            # Cross-profile protection: grant profile scope MUST match intent profile!
            if rscope.get("applicant_profile_id") and rscope["applicant_profile_id"] != intent.applicant_profile_id:
                continue
            if rscope.get("allowed_employers"):
                emp_low = (intent.employer_name or "").strip().lower()
                allowed_emps = {str(e).strip().lower() for e in rscope["allowed_employers"]}
                if emp_low not in allowed_emps:
                    continue
            if rscope.get("allowed_origins"):
                allowed_origs = {str(o).rstrip("/").lower() for o in rscope["allowed_origins"]}
                if intent.portal_origin.rstrip("/").lower() not in allowed_origs:
                    continue
            if rscope.get("allowed_job_categories") and job_category:
                if job_category.lower() not in {str(c).lower() for c in rscope["allowed_job_categories"]}:
                    continue
            if rscope.get("portal_origin") and rscope["portal_origin"].rstrip("/").lower() != intent.portal_origin.rstrip("/").lower():
                continue

            # Filter standard resource scope matchers
            std_scope = {
                k: v for k, v in rscope.items()
                if k not in ("allowed_employers", "allowed_origins", "allowed_job_categories", "portal_origin", "applicant_profile_id")
            }
            if std_scope and not matches_resource_scope(req_scope, std_scope):
                continue

            return g
        return None

    async def create_approval_request(
        self,
        session: AsyncSession,
        *,
        intent: ApplicationSubmissionIntentModel,
        actor_id: str,
        scope_notes: Optional[str] = None,
        expires_hours: int = 24,
        sensitive_statement_hashes: Optional[list[str]] = None,
    ) -> ApplicationSubmissionAuthorizationLinkModel:
        existing_pending = (
            await session.execute(
                select(ApplicationSubmissionAuthorizationLinkModel).where(
                    ApplicationSubmissionAuthorizationLinkModel.submission_intent_id == intent.id,
                    ApplicationSubmissionAuthorizationLinkModel.decision == "pending",
                    ApplicationSubmissionAuthorizationLinkModel.is_revoked.is_(False),
                )
            )
        ).scalars().first()
        if existing_pending:
            return existing_pending

        now = datetime.now(UTC)
        link = ApplicationSubmissionAuthorizationLinkModel(
            submission_intent_id=intent.id,
            applicant_profile_id=intent.applicant_profile_id,
            employer_name=intent.employer_name or "Employer",
            canonical_job_id=intent.canonical_job_id,
            portal_origin=intent.portal_origin,
            dossier_version=intent.dossier_version,
            authorization_mode=intent.authorization_mode,
            submission_action="application.submission.execute_authorized",
            sensitive_statement_hashes_json=list(sensitive_statement_hashes or []),
            scope_json={
                "applicant_profile_id": intent.applicant_profile_id,
                "canonical_job_id": intent.canonical_job_id,
                "portal_origin": intent.portal_origin,
                "employer_name": intent.employer_name,
                "dossier_version": intent.dossier_version,
            },
            decision="pending",
            actor=actor_id,
            notes=scope_notes,
            expires_at=now + timedelta(hours=expires_hours),
        )
        session.add(link)
        await session.flush()
        link.grant_ref = f"approval:{link.id}"

        session.add(
            ApplicationSubmissionAuditEventModel(
                submission_intent_id=intent.id,
                event_type=EventType.APPLICATION_SUBMISSION_APPROVAL_REQUIRED,
                actor=actor_id,
                severity="info",
                message=f"Requested explicit user submission approval '{link.id}' for '{intent.employer_name}'.",
                details_json={"approval_id": link.id, "portal_origin": intent.portal_origin},
            )
        )
        await session.flush()
        return link

    async def decide_approval(
        self,
        session: AsyncSession,
        *,
        approval_id: str,
        decision: str,
        actor_id: str,
        notes: Optional[str] = None,
        expires_hours: int = 24,
    ) -> ApplicationSubmissionAuthorizationLinkModel:
        link = (
            await session.execute(
                select(ApplicationSubmissionAuthorizationLinkModel).where(
                    ApplicationSubmissionAuthorizationLinkModel.id == approval_id
                )
            )
        ).scalar_one_or_none()
        if not link:
            raise ApprovalNotFoundError(f"Submission approval record '{approval_id}' was not found.")

        dec = decision.lower().strip()
        if dec not in ("approved", "rejected", "revoked"):
            raise SubmissionAuthorizationError(f"Invalid approval decision '{decision}'.")

        now = datetime.now(UTC)
        link.decision = dec
        link.actor = actor_id
        if notes:
            link.notes = notes
        link.decided_at = now
        if dec == "approved":
            link.is_revoked = False
            link.expires_at = now + timedelta(hours=expires_hours)
        elif dec == "revoked":
            link.is_revoked = True

        session.add(
            ApplicationSubmissionAuditEventModel(
                submission_intent_id=link.submission_intent_id,
                event_type=EventType.APPLICATION_SUBMISSION_AUTHORIZATION_VALIDATED,
                actor=actor_id,
                severity="info" if dec == "approved" else "warning",
                message=f"Submission approval '{link.id}' decided as '{dec}' by '{actor_id}'.",
                details_json={"approval_id": link.id, "decision": dec},
            )
        )
        await session.flush()
        return link


submission_authorization_gate = SubmissionAuthorizationGate()

