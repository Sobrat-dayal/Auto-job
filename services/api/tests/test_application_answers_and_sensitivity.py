"""Tests for Stage 31 Application Answer Resolver and Sensitivity Guards."""

import pytest
from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    AnswerReadinessState,
    AnswerSensitivityCategory,
    IntentCreateRequest,
)
from app.recruitment.applications.preparation.answers.resolver import answer_resolver_engine as answer_resolver
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.intents.registry import intent_registry


def test_sensitive_question_classification():
    # Work authorization
    is_sens, cat = answer_resolver.classify_sensitivity(
        "Are you legally authorized to work in the US without sponsorship?"
    )
    assert is_sens is True
    assert cat == AnswerSensitivityCategory.WORK_AUTH

    # Legal attestation
    is_sens, cat = answer_resolver.classify_sensitivity(
        "Do you certify under penalty of perjury that this application is accurate?"
    )
    assert is_sens is True
    assert cat == AnswerSensitivityCategory.LEGAL_ATTESTATION

    # Non-sensitive factual question
    is_sens, cat = answer_resolver.classify_sensitivity(
        "Which programming languages have you used professionally?"
    )
    assert is_sens is False
    assert cat is None


@pytest.mark.asyncio
async def test_resolve_answers_enforces_factual_validation_and_sensitivity():
    async with async_session_factory() as session:
        job = CanonicalJobModel(
            id="job_answers_test_01",
            display_title="Senior Backend Engineer",
            normalized_title="senior backend engineer",
            status="active",
        )
        session.add(job)
        await session.flush()

        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_test_answers",
                canonical_job_id="job_answers_test_01",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        manifest = dossier.answer_manifest
        assert manifest is not None
        assert len(manifest.items) >= 4

        # Years of experience should be resolved from profile
        exp_item = next(i for i in manifest.items if "experience" in i.question_text.lower())
        assert exp_item.readiness_state == AnswerReadinessState.APPROVED_REUSABLE.value
        assert exp_item.answer_text is not None

        # Legal attestation must require review/approval and NOT be auto-affirmed
        legal_item = next(i for i in manifest.items if "certify" in i.question_text.lower() or "accurate" in i.question_text.lower())
        assert legal_item.readiness_state == AnswerReadinessState.REQUIRES_REVIEW.value
        assert legal_item.is_sensitive is True
        assert legal_item.sensitivity_category == AnswerSensitivityCategory.LEGAL_ATTESTATION.value
