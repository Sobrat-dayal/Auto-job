"""Tests for Stage 31 Application Dossier Builder, Document Manifests, and Integrity."""

import json
import os
import tempfile
import pytest

from app.db.engine import async_session_factory
from app.db.models import CanonicalJobModel
from app.recruitment.applications.preparation.contracts import (
    DocumentType,
    DocumentValidationStatus,
    DossierStatus,
    IntentCreateRequest,
)
from app.recruitment.applications.preparation.documents.integrity import (
    document_integrity_validator,
)
from app.recruitment.applications.preparation.dossiers.builder import dossier_builder
from app.recruitment.applications.preparation.dossiers.export import dossier_exporter
from app.recruitment.applications.preparation.intents.registry import intent_registry


async def _seed_test_job(session, job_id: str):
    job = CanonicalJobModel(
        id=job_id,
        display_title="Senior Python Backend Engineer",
        normalized_title="senior python backend engineer",
        status="active",
        primary_url="https://boards.greenhouse.io/acme/jobs/101",
    )
    session.add(job)
    await session.flush()
    return job


@pytest.mark.asyncio
async def test_dossier_build_and_retrieval():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_dossier_test_01")
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_dossier_test_01",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        assert dossier is not None
        assert dossier.intent_id == intent.id
        assert dossier.version_number == 1
        assert dossier.status == DossierStatus.DRAFT.value
        assert dossier.canonical_job_ref is not None
        assert dossier.applicant_snapshot_ref is not None

        retrieved = await dossier_builder.get_by_id(session, dossier.id)
        assert retrieved is not None
        assert retrieved.id == dossier.id


@pytest.mark.asyncio
async def test_document_integrity_sha256_validation():
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(b"%PDF-1.4 sample resume content for testing SHA256 integrity.")
        tmp_path = tmp.name

    try:
        calculated_hash = document_integrity_validator.compute_sha256(tmp_path)
        assert calculated_hash is not None
        assert len(calculated_hash) == 64

        # Validate with correct hash
        status, msg, actual_hash, size = document_integrity_validator.validate_document(
            file_path=tmp_path,
            expected_format="pdf",
            expected_hash=calculated_hash,
        )
        assert status == DocumentValidationStatus.VALID
        assert actual_hash == calculated_hash
        assert size > 0

        # Validate with corrupted/mismatched hash
        wrong_hash = "0" * 64
        status_bad, msg_bad, actual_bad, _ = document_integrity_validator.validate_document(
            file_path=tmp_path,
            expected_format="pdf",
            expected_hash=wrong_hash,
        )
        assert status_bad == DocumentValidationStatus.CORRUPT
        assert "Hash mismatch" in msg_bad
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@pytest.mark.asyncio
async def test_document_future_upload_authorized_is_false():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_dossier_upload_auth")
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_dossier_upload_auth",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        contract = dossier_builder.to_contract(dossier)
        # All manifest items in Stage 31 MUST have future_upload_authorized = False
        for doc in dossier.document_manifest.items:
            assert doc.future_upload_authorized is False


@pytest.mark.asyncio
async def test_dossier_export():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_dossier_export_test")
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_dossier_export_test",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        export_path = await dossier_exporter.export_dossier(session, dossier)
        assert export_path is not None
        assert os.path.exists(export_path)

        with open(export_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
            assert manifest["dossier_id"] == dossier.id
            assert manifest["intent_id"] == intent.id
            assert manifest["version"] == 1


@pytest.mark.asyncio
async def test_stale_dossier_invalidation():
    async with async_session_factory() as session:
        await _seed_test_job(session, "job_stale_invalidation_test")
        intent, _ = await intent_registry.create_or_reuse_intent(
            session=session,
            owner_id="user_test",
            req=IntentCreateRequest(
                applicant_profile_id="prof_primary_applicant",
                canonical_job_id="job_stale_invalidation_test",
            ),
        )

        dossier = await dossier_builder.build_dossier(
            session=session,
            intent=intent,
            actor="test_runner",
        )

        updated_dossier = await dossier_builder.invalidate_stale_dossier(
            session=session,
            dossier_id=dossier.id,
            reason="Applicant profile updated with new certifications",
        )
        assert updated_dossier.status == DossierStatus.STALE.value
