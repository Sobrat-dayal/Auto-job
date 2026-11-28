"""Answer resolver with factual validation and sensitive question protection."""

from __future__ import annotations

import logging
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApplicationAnswerManifestItemModel,
    ApplicationAnswerManifestModel,
)
from app.recruitment.applications.preparation.contracts import (
    AnswerReadinessState,
    AnswerSensitivityCategory,
)
from app.recruitment.writing.service import writing_service

logger = logging.getLogger("autonom.recruitment.applications.preparation.answers.resolver")


class AnswerResolverEngine:
    """Resolves approved reusable answers, checks factual accuracy, and guards sensitive questions."""

    SENSITIVE_PATTERNS = {
        "work_auth": ["authorized to work", "visa sponsorship", "require sponsorship", "work authorization", "citizen", "permanent resident"],
        "legal_attestation": ["certify", "attest", "under penalty of perjury", "true and complete", "binding"],
        "background_check": ["background check", "drug screening", "felony", "criminal record", "credit check"],
        "disability": ["disability", "handicap", "physical impairment"],
        "veteran": ["veteran", "military service", "active duty", "protected veteran"],
        "demographic": ["race", "ethnicity", "gender identity", "sexual orientation"],
    }

    def classify_sensitivity(self, question_text: str) -> tuple[bool, Optional[AnswerSensitivityCategory]]:
        lower = question_text.lower()
        for cat_name, patterns in self.SENSITIVE_PATTERNS.items():
            if any(p in lower for p in patterns):
                return True, AnswerSensitivityCategory(cat_name)
        return False, None

    async def resolve_and_manifest_answers(
        self,
        session: AsyncSession,
        dossier_id: str,
        applicant_snapshot: dict[str, Any],
        job_data: dict[str, Any],
        extra_questions: Optional[list[dict[str, Any]]] = None,
    ) -> ApplicationAnswerManifestModel:
        items: list[ApplicationAnswerManifestItemModel] = []

        # Standard screening questions
        standard_questions = [
            {
                "key": "years_of_experience",
                "text": "How many years of relevant software engineering experience do you have?",
                "source_fact": "experience",
            },
            {
                "key": "highest_education",
                "text": "What is your highest level of completed education?",
                "source_fact": "education",
            },
            {
                "key": "work_authorization",
                "text": "Are you legally authorized to work in the United States without employer sponsorship?",
                "source_fact": "work_authorization_status",
            },
            {
                "key": "legal_accuracy_attestation",
                "text": "Do you certify that all information submitted in your application is accurate and true?",
                "source_fact": None,
            },
        ]

        if extra_questions:
            standard_questions.extend(extra_questions)

        has_unresolved_sensitive = False
        has_missing_facts = False

        for q in standard_questions:
            q_key = q["key"]
            q_text = q["text"]
            is_sens, sens_cat = self.classify_sensitivity(q_text)

            # Resolve factual value from applicant snapshot
            ans_text = None
            ans_source = "profile"
            provenance = None
            readiness = AnswerReadinessState.APPROVED_REUSABLE
            approval_status = "approved"

            if q_key == "years_of_experience":
                exps = applicant_snapshot.get("experience", [])
                years = sum(e.get("years", 1) for e in exps)
                ans_text = f"{years} year(s)"
                provenance = f"profile:{applicant_snapshot.get('version', 'v1')}:employments"
            elif q_key == "highest_education":
                edus = applicant_snapshot.get("education", [])
                if edus:
                    highest = edus[0].get("degree", "Degree")
                    ans_text = highest
                    provenance = f"profile:{applicant_snapshot.get('version', 'v1')}:educations"
                else:
                    ans_text = None
                    readiness = AnswerReadinessState.MISSING_FACT
                    has_missing_facts = True
            elif q_key == "work_authorization":
                work_auth = applicant_snapshot.get("work_authorization_status")
                if work_auth:
                    ans_text = "Yes" if "authorized" in work_auth else "No"
                    provenance = f"profile:{applicant_snapshot.get('version', 'v1')}:work_auth"
                    # Sensitive question requires user review if not explicitly pre-approved
                    readiness = AnswerReadinessState.REQUIRES_REVIEW
                    approval_status = "pending_approval"
                    has_unresolved_sensitive = True
                else:
                    # Unknown status: DO NOT INVENT STATUS!
                    ans_text = None
                    readiness = AnswerReadinessState.MISSING_FACT
                    approval_status = "pending_approval"
                    has_missing_facts = True
                    has_unresolved_sensitive = True
            elif q_key == "legal_accuracy_attestation":
                # Mandatory human gate: never automated!
                ans_text = None
                ans_source = "user_input"
                readiness = AnswerReadinessState.REQUIRES_REVIEW
                approval_status = "pending_approval"
                has_unresolved_sensitive = True
            else:
                # Custom question
                ans_text = q.get("default_answer")
                if not ans_text:
                    readiness = AnswerReadinessState.UNKNOWN_QUESTION

            items.append(ApplicationAnswerManifestItemModel(
                question_key=q_key,
                question_text=q_text,
                answer_text=ans_text,
                answer_source=ans_source,
                provenance_reference=provenance,
                readiness_state=readiness.value,
                is_sensitive=is_sens,
                sensitivity_category=sens_cat.value if sens_cat else None,
                approval_status=approval_status,
                confidence_score=1.0 if ans_text else 0.5,
            ))

        manifest = ApplicationAnswerManifestModel(
            dossier_id=dossier_id,
            total_answers=len(items),
            has_unresolved_sensitive=has_unresolved_sensitive,
            has_missing_facts=has_missing_facts,
            items=items,
        )
        session.add(manifest)
        await session.flush()
        return manifest


answer_resolver_engine = AnswerResolverEngine()
