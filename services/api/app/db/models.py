"""SQLAlchemy 2.x declarative ORM models for AUTONOM persistent storage."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(UTC)


def generate_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# A. Application Settings
# ---------------------------------------------------------------------------
class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    scope: Mapped[str] = mapped_column(String(64), default="system", nullable=False)


# ---------------------------------------------------------------------------
# B. Applicant Profiles & Portfolio Records
# ---------------------------------------------------------------------------
class ApplicantProfile(Base):
    __tablename__ = "applicant_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_name: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_info_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    education_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, default=list)
    experience_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, default=list)
    career_preferences_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    skills: Mapped[list["VerifiedSkill"]] = relationship(
        "VerifiedSkill", back_populates="profile", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["ProfileEvidence"]] = relationship(
        "ProfileEvidence", back_populates="profile", cascade="all, delete-orphan"
    )
    resumes: Mapped[list["ResumeVersion"]] = relationship(
        "ResumeVersion", back_populates="profile", cascade="all, delete-orphan"
    )
    match_evaluations: Mapped[list["JobMatchEvaluationModel"]] = relationship(
        "JobMatchEvaluationModel", back_populates="profile", cascade="all, delete-orphan"
    )


class VerifiedSkill(Base):
    __tablename__ = "verified_skills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), default="technical", nullable=False)
    evidence_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile", back_populates="skills")


class ProfileEvidence(Base):
    __tablename__ = "profile_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)  # github_commit, diploma, cert, doc
    project_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile", back_populates="evidence")


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    template_id: Mapped[str] = mapped_column(String(64), default="standard_ats", nullable=False)
    artifact_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    target_role: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)

    profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile", back_populates="resumes")


# ---------------------------------------------------------------------------
# C. Job Sources, Listings, Matches & Applications
# ---------------------------------------------------------------------------
class JobSource(Base):
    __tablename__ = "job_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    platform_name: Mapped[str] = mapped_column(String(64), nullable=False)  # linkedin, greenhouse, lever, indeed
    source_type: Mapped[str] = mapped_column(String(32), default="web", nullable=False)
    source_url: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connector_config_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_status: Mapped[str | None] = mapped_column(String(256), nullable=True)

    listings: Mapped[list["JobListing"]] = relationship(
        "JobListing", back_populates="source", cascade="all, delete-orphan"
    )


class JobListing(Base):
    __tablename__ = "job_listings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    company: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    work_arrangement: Mapped[str | None] = mapped_column(String(32), nullable=True)  # remote, hybrid, onsite
    salary_range: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_url: Mapped[str] = mapped_column(String(512), nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)

    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_job_listings_source_external_id"),)

    source: Mapped["JobSource"] = relationship("JobSource", back_populates="listings")
    matches: Mapped[list["JobMatch"]] = relationship("JobMatch", back_populates="job", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(
        "Application", back_populates="job", cascade="all, delete-orphan"
    )
    intelligence_record: Mapped["JobIntelligenceRecordModel | None"] = relationship(
        "JobIntelligenceRecordModel", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    match_evaluations: Mapped[list["JobMatchEvaluationModel"]] = relationship(
        "JobMatchEvaluationModel", back_populates="job", cascade="all, delete-orphan"
    )
    opportunity_queue_entries: Mapped[list["RecruitmentOpportunityQueueModel"]] = relationship(
        "RecruitmentOpportunityQueueModel", back_populates="job", cascade="all, delete-orphan"
    )
    change_events: Mapped[list["RecruitmentJobChangeEventModel"]] = relationship(
        "RecruitmentJobChangeEventModel", back_populates="job", cascade="all, delete-orphan"
    )


class JobMatch(Base):
    __tablename__ = "job_matches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[float] = mapped_column(Float, nullable=False, index=True)  # 0.0 - 1.0
    matching_factors_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    missing_requirements_json: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    eligibility_status: Mapped[str] = mapped_column(String(32), default="eligible", nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    evaluator_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)

    job: Mapped["JobListing"] = relationship("JobListing", back_populates="matches")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("resume_versions.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False, index=True
    )  # draft, ready, submitted, rejected, interviewing, offered
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    confirmation_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    authorization_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)

    job: Mapped["JobListing"] = relationship("JobListing", back_populates="applications")
    attempts: Mapped[list["ApplicationAttempt"]] = relationship(
        "ApplicationAttempt", back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationAttempt(Base):
    __tablename__ = "application_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    application_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False)  # pending, submitted, failed, interrupted
    failure_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmation_evidence_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    retry_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)

    application: Mapped["Application"] = relationship("Application", back_populates="attempts")


# ---------------------------------------------------------------------------
# C1. Job Intelligence Models (Stage 28)
# ---------------------------------------------------------------------------
class JobIntelligenceRecordModel(Base):
    __tablename__ = "job_intelligence_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    canonical_job_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extractor_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(32), default="NotAnalyzed", nullable=False, index=True)
    job_title: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    role_family: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    seniority: Mapped[str | None] = mapped_column(String(64), nullable=True)
    overall_confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    responsibilities_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    employment_conditions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    compensation_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    eligibility_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    deadlines_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    data_quality_warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="not_needed", nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    job: Mapped["JobListing"] = relationship("JobListing", back_populates="intelligence_record")
    requirements: Mapped[list["JobRequirementModel"]] = relationship(
        "JobRequirementModel", back_populates="intelligence", cascade="all, delete-orphan"
    )
    requirement_groups: Mapped[list["JobRequirementGroupModel"]] = relationship(
        "JobRequirementGroupModel", back_populates="intelligence", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["JobRequirementEvidenceModel"]] = relationship(
        "JobRequirementEvidenceModel", back_populates="intelligence", cascade="all, delete-orphan"
    )
    conflicts: Mapped[list["JobIntelligenceConflictModel"]] = relationship(
        "JobIntelligenceConflictModel", back_populates="intelligence", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["JobIntelligenceReviewModel"]] = relationship(
        "JobIntelligenceReviewModel", back_populates="intelligence", cascade="all, delete-orphan"
    )
    versions: Mapped[list["JobIntelligenceVersionModel"]] = relationship(
        "JobIntelligenceVersionModel", back_populates="intelligence", cascade="all, delete-orphan"
    )


class JobRequirementGroupModel(Base):
    __tablename__ = "job_requirement_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_requirement_groups.id", ondelete="CASCADE"), nullable=True
    )
    operator: Mapped[str] = mapped_column(String(32), default="AND", nullable=False)
    min_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="requirement_groups"
    )
    requirements: Mapped[list["JobRequirementModel"]] = relationship(
        "JobRequirementModel", back_populates="group"
    )


class JobRequirementModel(Base):
    __tablename__ = "job_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_requirement_groups.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(32), default="Mandatory", nullable=False, index=True)
    qualification_type: Mapped[str] = mapped_column(String(32), default="TECHNICAL_SKILL", nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    min_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_negated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), default="STRONGLY_SUPPORTED", nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="requirements"
    )
    group: Mapped["JobRequirementGroupModel | None"] = relationship(
        "JobRequirementGroupModel", back_populates="requirements"
    )
    evidence: Mapped[list["JobRequirementEvidenceModel"]] = relationship(
        "JobRequirementEvidenceModel", back_populates="requirement", cascade="all, delete-orphan"
    )


class JobRequirementEvidenceModel(Base):
    __tablename__ = "job_requirement_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    requirement_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_requirements.id", ondelete="CASCADE"), nullable=True, index=True
    )
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_observation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    section_name: Mapped[str] = mapped_column(String(64), default="MINIMUM_QUALIFICATIONS", nullable=False)
    supporting_text: Mapped[str] = mapped_column(Text, nullable=False)
    start_char: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    end_char: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quote_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), default="DETERMINISTIC_RULES", nullable=False)
    verified_in_source: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    requirement: Mapped["JobRequirementModel | None"] = relationship(
        "JobRequirementModel", back_populates="evidence"
    )
    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="evidence"
    )


class JobIntelligenceConflictModel(Base):
    __tablename__ = "job_intelligence_conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_a_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_a_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_b_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_b_text: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_strategy: Mapped[str] = mapped_column(String(64), default="PENDING", nullable=False)
    resolved_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="conflicts"
    )


class JobIntelligenceReviewModel(Base):
    __tablename__ = "job_intelligence_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requirement_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_requirements.id", ondelete="SET NULL"), nullable=True
    )
    conflict_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_intelligence_conflicts.id", ondelete="SET NULL"), nullable=True
    )
    review_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False, index=True)
    reviewer_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="reviews"
    )


class JobIntelligenceVersionModel(Base):
    __tablename__ = "job_intelligence_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intelligence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intelligence: Mapped["JobIntelligenceRecordModel"] = relationship(
        "JobIntelligenceRecordModel", back_populates="versions"
    )


# ---------------------------------------------------------------------------
# C3. Stage 29 Applicant-to-Job Matching, Eligibility & Ranking Models
# ---------------------------------------------------------------------------
class JobMatchEvaluationModel(Base):
    __tablename__ = "job_match_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applicant_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_intelligence_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    career_strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    rubric_id: Mapped[str] = mapped_column(String(64), default="rubric_default_v1", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False, index=True)
    eligibility_outcome: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    relevance_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    mandatory_coverage_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    preferred_coverage_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_completeness_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ranking_uncertainty_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    application_readiness: Mapped[str] = mapped_column(String(64), default="not_ready", nullable=False)
    hard_policy_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    hard_policy_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    score_components_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    input_snapshots_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    gaps_summary_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    recommendation_tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile", back_populates="match_evaluations")
    job: Mapped["JobListing"] = relationship("JobListing", back_populates="match_evaluations")
    requirements: Mapped[list["JobMatchRequirementResultModel"]] = relationship(
        "JobMatchRequirementResultModel", back_populates="evaluation", cascade="all, delete-orphan"
    )
    groups: Mapped[list["JobMatchLogicalGroupResultModel"]] = relationship(
        "JobMatchLogicalGroupResultModel", back_populates="evaluation", cascade="all, delete-orphan"
    )
    gaps: Mapped[list["JobMatchGapModel"]] = relationship(
        "JobMatchGapModel", back_populates="evaluation", cascade="all, delete-orphan"
    )
    review_requests: Mapped[list["JobMatchReviewRequestModel"]] = relationship(
        "JobMatchReviewRequestModel", back_populates="evaluation", cascade="all, delete-orphan"
    )


class JobMatchRequirementResultModel(Base):
    __tablename__ = "job_match_requirement_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_match_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requirement_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requirement_name: Mapped[str] = mapped_column(String(256), nullable=False)
    requirement_category: Mapped[str] = mapped_column(String(32), nullable=False)
    match_category: Mapped[str] = mapped_column(String(64), nullable=False)
    applicant_claim_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    applicant_evidence_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_evidence_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_satisfied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    evaluation: Mapped["JobMatchEvaluationModel"] = relationship("JobMatchEvaluationModel", back_populates="requirements")


class JobMatchLogicalGroupResultModel(Base):
    __tablename__ = "job_match_logical_group_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_match_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    group_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operator: Mapped[str] = mapped_column(String(32), nullable=False)
    target_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    satisfied_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_satisfied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_unknown: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluation: Mapped["JobMatchEvaluationModel"] = relationship("JobMatchEvaluationModel", back_populates="groups")


class JobMatchGapModel(Base):
    __tablename__ = "job_match_gaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_match_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requirement_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gap_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    skill_or_qualification: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    remediation_suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluation: Mapped["JobMatchEvaluationModel"] = relationship("JobMatchEvaluationModel", back_populates="gaps")


class JobMatchReviewRequestModel(Base):
    __tablename__ = "job_match_review_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_match_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    review_type: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    evaluation: Mapped["JobMatchEvaluationModel"] = relationship("JobMatchEvaluationModel", back_populates="review_requests")


class JobMatchRubricModel(Base):
    __tablename__ = "job_match_rubrics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weights_json: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    missing_data_policy: Mapped[str] = mapped_column(String(32), default="conservative", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class JobMatchRankingModel(Base):
    __tablename__ = "job_match_rankings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    rubric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    total_jobs_evaluated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ranked_items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class JobMatchSimulationModel(Base):
    __tablename__ = "job_match_simulations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(128), nullable=False)
    hypothetical_adjustments_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    original_relevance_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    simulated_relevance_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    original_eligibility: Mapped[str] = mapped_column(String(64), nullable=False)
    simulated_eligibility: Mapped[str] = mapped_column(String(64), nullable=False)
    diff_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class JobMatchAuditEventModel(Base):
    __tablename__ = "job_match_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict, nullable=True)
    actor_id: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


# ---------------------------------------------------------------------------
# D. Persistent Tasks, Task Events & Worker Runs
# ---------------------------------------------------------------------------
class TaskModel(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    progress_message: Mapped[str | None] = mapped_column(String(512), nullable=True)
    input_payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    output_result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    owner_context: Mapped[str | None] = mapped_column(String(64), default="user", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    error_info_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    events: Mapped[list["TaskEventModel"]] = relationship(
        "TaskEventModel", back_populates="task", cascade="all, delete-orphan"
    )
    worker_runs: Mapped[list["WorkerRunModel"]] = relationship(
        "WorkerRunModel", back_populates="task", cascade="all, delete-orphan"
    )


class TaskEventModel(Base):
    __tablename__ = "task_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    state_transition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sequence_num: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    task: Mapped["TaskModel"] = relationship("TaskModel", back_populates="events")


class WorkerRunModel(Base):
    __tablename__ = "worker_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    worker_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    end_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    execution_result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    failure_class: Mapped[str | None] = mapped_column(String(128), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    task: Mapped["TaskModel"] = relationship("TaskModel", back_populates="worker_runs")


# ---------------------------------------------------------------------------
# E. Agent Definitions & Metadata
# ---------------------------------------------------------------------------
class AgentDefinitionModel(Base):
    __tablename__ = "agent_definitions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(128), nullable=False)
    capabilities_json: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    config_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# F. Artifacts & Credential References
# ---------------------------------------------------------------------------
class ArtifactModel(Base):
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # resume_pdf, report, document
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    related_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    related_profile_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    related_application_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    retention_class: Mapped[str] = mapped_column(String(32), default="permanent", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class CredentialReferenceModel(Base):
    __tablename__ = "credential_references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    provider: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    credential_type: Mapped[str] = mapped_column(String(32), default="api_key", nullable=False)
    windows_cred_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    encrypted_blob: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    last_validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# ---------------------------------------------------------------------------
# G. Security Audit Events
# ---------------------------------------------------------------------------
class AuditEventModel(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    actor_id: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), default="success", nullable=False)  # success, denied, failed
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    safe_metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)


# ---------------------------------------------------------------------------
# H. AI Model Registry, Inference Requests & Routing Preferences (Stage 11)
# ---------------------------------------------------------------------------
class AIModelRecord(Base):
    __tablename__ = "ai_models"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)  # provider_id:model_id
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(32), default="local", nullable=False)  # local or cloud
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    context_window: Mapped[int] = mapped_column(Integer, default=8192, nullable=False)
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=4096, nullable=False)
    capabilities_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    pricing_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    reported_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantization: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    last_invoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class AIInferenceRequestRecord(Base):
    __tablename__ = "ai_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    task_category: Mapped[str] = mapped_column(String(64), default="general_conversation", nullable=False, index=True)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    routing_strategy: Mapped[str] = mapped_column(String(32), default="local_first", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False, index=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_source: Mapped[str] = mapped_column(String(32), default="reported", nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_to_first_token_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    routing_decision_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    prompt_preview: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AIRoutingPreferenceRecord(Base):
    __tablename__ = "ai_routing_preferences"

    category: Mapped[str] = mapped_column(String(64), primary_key=True)
    preferred_provider: Mapped[str] = mapped_column(String(64), default="ollama", nullable=False)
    preferred_model: Mapped[str] = mapped_column(String(128), default="llama3.1:8b", nullable=False)
    fallback_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fallback_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_local_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# S. Multi-Agent Orchestration Models (Stage 12)
# ---------------------------------------------------------------------------

class WorkflowRecord(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False, index=True)
    active_plan_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    priority: Mapped[str] = mapped_column(String(32), default="normal", nullable=False)
    context_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    constraints_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    total_steps: Mapped[int] = mapped_column(Integer, default=0)
    completed_steps: Mapped[int] = mapped_column(Integer, default=0)
    failed_steps: Mapped[int] = mapped_column(Integer, default=0)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    plans: Mapped[list["WorkflowPlanRecord"]] = relationship(back_populates="workflow", cascade="all, delete-orphan")
    steps: Mapped[list["WorkflowStepRecord"]] = relationship(back_populates="workflow", cascade="all, delete-orphan")


class WorkflowPlanRecord(Base):
    __tablename__ = "workflow_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    plan_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    success_criteria_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    workflow: Mapped["WorkflowRecord"] = relationship(back_populates="plans")
    steps: Mapped[list["WorkflowStepRecord"]] = relationship(back_populates="plan", cascade="all, delete-orphan")


class WorkflowStepRecord(Base):
    __tablename__ = "workflow_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    input_bindings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    output_result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_info_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verification_result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    workflow: Mapped["WorkflowRecord"] = relationship(back_populates="steps")
    plan: Mapped["WorkflowPlanRecord"] = relationship(back_populates="steps")

    __table_args__ = (
        UniqueConstraint("workflow_id", "plan_id", "step_id", name="uq_workflow_plan_step"),
    )


class WorkflowDependencyRecord(Base):
    __tablename__ = "workflow_dependencies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    depends_on_step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AgentExecutionRecord(Base):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    model_used: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AgentMessageRecord(Base):
    __tablename__ = "agent_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class VerificationResultRecord(Base):
    __tablename__ = "verification_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_type: Mapped[str] = mapped_column(String(32), default="deterministic", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class RecoveryAttemptRecord(Base):
    __tablename__ = "recovery_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    failure_category: Mapped[str] = mapped_column(String(64), nullable=False)
    recovery_action: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AgentConfigurationRecord(Base):
    __tablename__ = "agent_configurations"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    concurrency_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, default=0.2, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2048, nullable=False)
    local_first: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    cloud_permitted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allowed_capabilities_json: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    custom_settings_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# K. Stage 14: Central Authorization, Policies, Grants & Approvals
# ---------------------------------------------------------------------------
class AuthorizationPolicyRecord(Base):
    __tablename__ = "authorization_policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subject_scope: Mapped[str] = mapped_column(String(128), default="*", nullable=False)  # agent_id, role:*, or *
    category_scope: Mapped[str] = mapped_column(String(64), default="*", nullable=False)
    action_scope_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    resource_scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    effect: Mapped[str] = mapped_column(String(32), default="allow", nullable=False)  # allow, deny, require_approval
    conditions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class AuthorizationPolicyVersionRecord(Base):
    __tablename__ = "authorization_policy_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    policy_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("authorization_policies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    modified_by: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    change_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AuthorizationGrantRecord(Base):
    __tablename__ = "authorization_grants"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    grant_type: Mapped[str] = mapped_column(String(32), default="standing", nullable=False)  # standing, workflow_scoped, task_scoped, time_limited, one_time
    subject_type: Mapped[str] = mapped_column(String(32), default="agent", nullable=False)  # user, agent, workflow
    subject_id: Mapped[str] = mapped_column(String(128), default="*", nullable=False)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    allowed_capabilities_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    resource_scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    risk_limit: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)  # low, moderate, high, critical
    valid_from: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApprovalRequestRecord(Base):
    __tablename__ = "approval_requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    resource_scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    parameters_digest: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 hash of parameters
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, approved, denied, expired, cancelled, revoked, consumed
    approval_mode: Mapped[str] = mapped_column(String(32), default="one_time", nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AuthorizationDecisionRecord(Base):
    __tablename__ = "authorization_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)  # allow, deny, require_approval
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    grant_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason_code: Mapped[str] = mapped_column(String(64), default="POLICY_EVALUATED", nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class EmergencyStopStateRecord(Base):
    __tablename__ = "emergency_stop_state"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="global_state")
    is_emergency_stop_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emergency_stop_activated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    emergency_stop_activated_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    emergency_stop_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_automation_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    automation_paused_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    automation_paused_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    automation_pause_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# Stage 15: Persistent Agent Memory & Hybrid Retrieval Engine
# ---------------------------------------------------------------------------
class MemoryRecord(Base):
    __tablename__ = "memory_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    memory_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # working, episodic, semantic, procedural
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    owner_scope: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # user, applicant_profile, workflow, task, agent, project, integration, shared
    scope_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)  # user_statement, verified_profile, document, task_execution, tool_output, external_source, ai_synthesis
    source_ref: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified", nullable=False, index=True)  # verified, user_confirmed, evidence_supported, unverified, conflicted, superseded, expired, rejected
    confidence_category: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)  # high, medium, low, unrated
    sensitivity_category: Mapped[str] = mapped_column(String(32), default="internal", nullable=False, index=True)  # public, internal, personal, sensitive, restricted, secret
    visibility_policy: Mapped[str] = mapped_column(String(32), default="scoped", nullable=False)  # scoped, shared, private
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    last_accessed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    superseded_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    embedding_model_id: Mapped[str] = mapped_column(String(64), default="local-minilm-l6", nullable=False)
    embedding_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    embedding_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, completed, failed, not_required
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # sha256
    retention_policy: Mapped[str] = mapped_column(String(32), default="permanent", nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class MemoryEmbeddingRecord(Base):
    __tablename__ = "memory_embeddings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    memory_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    embedding_model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    vector_json: Mapped[list[float]] = mapped_column(JSON, nullable=False)  # JSON-encoded array of float embeddings
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MemoryConflictRecord(Base):
    __tablename__ = "memory_conflicts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    memory_id_a: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    memory_id_b: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    conflict_type: Mapped[str] = mapped_column(String(64), default="contradiction", nullable=False)  # contradiction, outdated_preference, scope_mismatch
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False, index=True)  # unresolved, resolved, dismissed
    resolution_action: Mapped[str | None] = mapped_column(String(64), nullable=True)  # supersede, keep_both, edit, reject
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ProceduralMemoryRecord(Base):
    __tablename__ = "procedural_memories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    procedure_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    required_inputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    preconditions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    expected_outputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    verification_requirements_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    required_permissions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="candidate", nullable=False, index=True)  # candidate, validated, deprecated, rejected
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MemoryAccessEventRecord(Base):
    __tablename__ = "memory_access_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    memory_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)  # read, search, create, update, delete, export, consolidate
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)  # allowed, denied
    reason: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


# ---------------------------------------------------------------------------
# Stage 16: Browser Automation Models
# ---------------------------------------------------------------------------
class BrowserSessionRecord(Base):
    __tablename__ = "browser_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    profile_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    browser_type: Mapped[str] = mapped_column(String(32), default="chromium", nullable=False)
    channel: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False, index=True)  # created, launching, running, paused, error, closed
    is_headless: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active_tab_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    viewport_width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    viewport_height: Mapped[int] = mapped_column(Integer, default=800, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(256), nullable=True)
    locale: Mapped[str] = mapped_column(String(32), default="en-US", nullable=False)
    timezone_id: Mapped[str] = mapped_column(String(64), default="America/New_York", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    tabs: Mapped[list["BrowserTabRecord"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class BrowserTabRecord(Base):
    __tablename__ = "browser_tabs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), ForeignKey("browser_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    tab_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False, index=True)  # active, navigating, ready, crashed, closed
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    session: Mapped["BrowserSessionRecord"] = relationship(back_populates="tabs")


class BrowserTaskRecord(Base):
    __tablename__ = "browser_tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str] = mapped_column(String(64), default="browser_agent", nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, running, completed, failed, cancelled
    current_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class BrowserActionRecord(Base):
    __tablename__ = "browser_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tab_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # navigate, click, fill, select, check, press_key, inspect_dom, download, screenshot
    target_locator: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, executing, succeeded, failed, blocked
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenshot_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class BrowserProfileRecord(Base):
    __tablename__ = "browser_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    storage_path: Mapped[str] = mapped_column(String(256), nullable=False)
    is_authenticated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    domain_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class BrowserDownloadRecord(Base):
    __tablename__ = "browser_downloads"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tab_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suggested_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    destination_path: Mapped[str] = mapped_column(String(256), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False, index=True)  # in_progress, completed, failed, cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


# ===========================================================================
# Stage 17: Windows Structural UI Automation Models
# ===========================================================================

class DesktopSessionRecord(Base):
    __tablename__ = "desktop_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    wts_session_id: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)  # active, locked, disconnected, unavailable
    desktop_name: Mapped[str] = mapped_column(String(128), default="Default", nullable=False)
    user_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    resolution: Mapped[str] = mapped_column(String(64), default="1920x1080", nullable=False)
    is_interactive: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_active_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class DesktopApplicationRecord(Base):
    __tablename__ = "desktop_applications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    executable_path: Mapped[str] = mapped_column(String(512), nullable=False)
    executable_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    publisher: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_allowed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(32), default="LOW", nullable=False)
    integrity_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class DesktopWindowRecord(Base):
    __tablename__ = "desktop_windows"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # window_ref: win_{hwnd}_{pid}
    hwnd: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    pid: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    window_class: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    process_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_foreground: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_minimized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_maximized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bounds_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_inspected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class DesktopTaskRecord(Base):
    __tablename__ = "desktop_tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str] = mapped_column(String(64), default="windows_computer_agent", nullable=False, index=True)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    target_app: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, running, completed, failed, cancelled
    current_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class DesktopActionRecord(Base):
    __tablename__ = "desktop_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # invoke, set_value, select, toggle, expand, collapse, scroll, read_text, activate_window, close_window, press_key
    target_window_ref: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    target_element_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, executing, succeeded, failed, blocked
    verification_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)  # verified, failed, unknown, skipped
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class DesktopSnapshotRecord(Base):
    __tablename__ = "desktop_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    window_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    node_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tree_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    token_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


# =========================================================================
# Stage 18: Visual Computer Automation Records
# =========================================================================


class VisualCaptureSessionRecord(Base):
    __tablename__ = "visual_capture_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    target_type: Mapped[str] = mapped_column(String(32), default="display", nullable=False)
    target_hwnd: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="mss", nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="idle", nullable=False, index=True)
    frame_rate_limit: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    frames_captured: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class VisualFrameRecord(Base):
    __tablename__ = "visual_frames"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    frame_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    dpi_scale: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class VisualActionRecord(Base):
    __tablename__ = "visual_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_point_x: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_point_y: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_element: Mapped[str | None] = mapped_column(String(256), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="skipped", nullable=False)
    visual_difference: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class VisualTaskRecord(Base):
    __tablename__ = "visual_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    steps_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_steps: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# =============================================================================
# Stage 19: Hybrid Computer Interaction & Multi-Method Automation Models
# =============================================================================

class HybridSessionRecord(Base):
    __tablename__ = "hybrid_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), default="Unified Session", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    browser_session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    desktop_window_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class HybridTaskRecord(Base):
    __tablename__ = "hybrid_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    selected_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_surface: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fallback_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RoutingDecisionRecord(Base):
    __tablename__ = "routing_decisions"

    decision_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    task_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_method: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MethodAttemptRecord(Base):
    __tablename__ = "method_attempts"

    attempt_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    step_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="not_verified", nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


# =============================================================================
# Stage 20: Workflow Reliability, Action Recording, Procedures & Recovery
# =============================================================================

class RecordingSessionRecord(Base):
    __tablename__ = "recording_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), default="Recording Session", nullable=False)
    owner_id: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="USER_INITIATED", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False, index=True)
    workflow_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    allowed_app_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    allowed_web_origins_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    captured_actions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    integrity_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RecordedActionRecord(Base):
    __tablename__ = "recorded_actions"

    action_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    sequence_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_adapter: Mapped[str] = mapped_column(String(32), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_summary: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    target_identity_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    verification_outcome: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ProcedureDefinitionRecord(Base):
    __tablename__ = "procedure_definitions"

    procedure_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False, index=True)
    latest_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class ProcedureVersionRecord(Base):
    __tablename__ = "procedure_versions"

    version_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    procedure_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    parameters_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="LOW", nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ProcedureExecutionRecord(Base):
    __tablename__ = "procedure_executions"

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    procedure_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="automatic_authorized", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    current_step_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_steps_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    latest_checkpoint_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    side_effect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ExecutionCheckpointRecord(Base):
    __tablename__ = "execution_checkpoints"

    checkpoint_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    execution_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    procedure_id: Mapped[str] = mapped_column(String(64), nullable=False)
    procedure_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    step_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checkpoint_type: Mapped[str] = mapped_column(String(32), default="step", nullable=False)
    completed_step_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    fingerprint_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    integrity_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ExternalSideEffectRecord(Base):
    __tablename__ = "external_side_effects"

    effect_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    execution_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    intent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action_category: Mapped[str] = mapped_column(String(64), nullable=False)
    destination: Mapped[str] = mapped_column(String(256), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), default="dispatched", nullable=False)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    dispatched_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RecoveryPlanRecord(Base):
    __tablename__ = "recovery_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    execution_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    checkpoint_id: Mapped[str] = mapped_column(String(64), nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    can_resume: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    steps_to_skip_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    steps_to_execute_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# S. Stage 30 Continuous Recruitment Monitoring, Opportunity Queue & Alerts
# ---------------------------------------------------------------------------
class RecruitmentMonitoringProfileModel(Base):
    __tablename__ = "recruitment_monitoring_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    career_strategy_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    career_strategy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_scope_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    role_scope_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    location_scope_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    alert_preferences_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    resource_limits_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    review_rules_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    watches: Mapped[list["RecruitmentJobWatchModel"]] = relationship(
        "RecruitmentJobWatchModel", back_populates="profile", cascade="all, delete-orphan"
    )


class RecruitmentJobWatchModel(Base):
    __tablename__ = "recruitment_job_watches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_monitoring_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    watch_type: Mapped[str] = mapped_column(String(64), default="career_strategy", nullable=False)
    career_strategy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_sources_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    employer_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    role_filters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    location_filters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    schedule_config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    alert_rules_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    error_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_due_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    profile: Mapped["RecruitmentMonitoringProfileModel"] = relationship(
        "RecruitmentMonitoringProfileModel", back_populates="watches"
    )
    runs: Mapped[list["RecruitmentMonitoringRunModel"]] = relationship(
        "RecruitmentMonitoringRunModel", back_populates="watch", cascade="all, delete-orphan"
    )


class RecruitmentMonitoringRunModel(Base):
    __tablename__ = "recruitment_monitoring_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    watch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_job_watches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    watch_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(64), default="scheduled", nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sources_checked_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    career_strategy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    authorization_context_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    resource_budget_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    current_phase: Mapped[str] = mapped_column(String(64), default="discovering", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False, index=True)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sources_checked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_observations_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_observations_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    canonical_jobs_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    canonical_jobs_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    intelligence_analyses_triggered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    matches_recalculated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    queue_entries_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    alerts_generated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_references_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    checkpoint_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    watch: Mapped["RecruitmentJobWatchModel"] = relationship("RecruitmentJobWatchModel", back_populates="runs")
    change_events: Mapped[list["RecruitmentJobChangeEventModel"]] = relationship(
        "RecruitmentJobChangeEventModel", back_populates="run", cascade="all, delete-orphan"
    )


class RecruitmentJobChangeEventModel(Base):
    __tablename__ = "recruitment_job_change_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("recruitment_monitoring_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    change_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_material: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    field_name: Mapped[str] = mapped_column(String(128), nullable=False)
    previous_value_json: Mapped[Any] = mapped_column(JSON, nullable=True)
    current_value_json: Mapped[Any] = mapped_column(JSON, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)

    job: Mapped["JobListing"] = relationship("JobListing", back_populates="change_events")
    run: Mapped["RecruitmentMonitoringRunModel | None"] = relationship(
        "RecruitmentMonitoringRunModel", back_populates="change_events"
    )


class RecruitmentOpportunityQueueModel(Base):
    __tablename__ = "recruitment_opportunity_queue"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    career_strategy_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    match_evaluation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_match_evaluations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    priority: Mapped[str] = mapped_column(String(32), default="normal", nullable=False, index=True)
    queue_status: Mapped[str] = mapped_column(String(32), default="newly_discovered", nullable=False, index=True)
    eligibility_state: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False)
    policy_state: Mapped[str] = mapped_column(String(32), default="passed", nullable=False)
    review_requirements_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    job_availability: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    user_action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    user_action_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ready_for_preparation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    stage31_candidate_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "canonical_job_id",
            "applicant_profile_id",
            "career_strategy_id",
            name="uq_opportunity_queue_job_applicant_strategy",
        ),
    )

    job: Mapped["JobListing"] = relationship("JobListing", back_populates="opportunity_queue_entries")
    history: Mapped[list["RecruitmentOpportunityQueueHistoryModel"]] = relationship(
        "RecruitmentOpportunityQueueHistoryModel", back_populates="queue_entry", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["RecruitmentAlertEventModel"]] = relationship(
        "RecruitmentAlertEventModel", back_populates="queue_entry", cascade="all, delete-orphan"
    )


class RecruitmentOpportunityQueueHistoryModel(Base):
    __tablename__ = "recruitment_opportunity_queue_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    queue_entry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_opportunity_queue.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    new_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    queue_entry: Mapped["RecruitmentOpportunityQueueModel"] = relationship(
        "RecruitmentOpportunityQueueModel", back_populates="history"
    )


class RecruitmentAlertRuleModel(Base):
    __tablename__ = "recruitment_alert_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    profile_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    watch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    trigger_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    conditions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    delivery_channels_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    events: Mapped[list["RecruitmentAlertEventModel"]] = relationship(
        "RecruitmentAlertEventModel", back_populates="rule", cascade="all, delete-orphan"
    )


class RecruitmentAlertEventModel(Base):
    __tablename__ = "recruitment_alert_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("recruitment_alert_rules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    queue_entry_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("recruitment_opportunity_queue.id", ondelete="CASCADE"), nullable=True, index=True
    )
    canonical_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), default="info", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    deep_link: Mapped[str | None] = mapped_column(String(512), nullable=True)
    event_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)

    rule: Mapped["RecruitmentAlertRuleModel | None"] = relationship(
        "RecruitmentAlertRuleModel", back_populates="events"
    )
    queue_entry: Mapped["RecruitmentOpportunityQueueModel | None"] = relationship(
        "RecruitmentOpportunityQueueModel", back_populates="alerts"
    )
    outbox_items: Mapped[list["RecruitmentNotificationOutboxModel"]] = relationship(
        "RecruitmentNotificationOutboxModel", back_populates="alert_event", cascade="all, delete-orphan"
    )


class RecruitmentNotificationOutboxModel(Base):
    __tablename__ = "recruitment_notification_outbox"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    alert_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_alert_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    delivery_channel: Mapped[str] = mapped_column(String(32), default="in_app", nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    deferred_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    alert_event: Mapped["RecruitmentAlertEventModel"] = relationship(
        "RecruitmentAlertEventModel", back_populates="outbox_items"
    )


class RecruitmentWorkerLeaseModel(Base):
    __tablename__ = "recruitment_worker_leases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    lease_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    owner_worker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class RecruitmentMonitoringHealthModel(Base):
    __tablename__ = "recruitment_monitoring_health"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    component: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class RecruitmentMonitoringSettingsModel(Base):
    __tablename__ = "recruitment_monitoring_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    background_monitoring_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    start_at_windows_signin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    minimize_to_tray: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_interval_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    global_concurrency_limit: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    daily_request_budget: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    pause_on_battery: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quiet_hours_start: Mapped[str] = mapped_column(String(8), default="22:00", nullable=False)
    quiet_hours_end: Mapped[str] = mapped_column(String(8), default="08:00", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    notification_privacy_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# =============================================================================
# Stage 27: Multi-Source Job Aggregation & Canonical Database Models
# =============================================================================

class CanonicalEmployerModel(Base):
    __tablename__ = "canonical_employers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    legal_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    organization_type: Mapped[str] = mapped_column(String(64), default="direct_employer", nullable=False)
    identity_status: Mapped[str] = mapped_column(String(32), default="probable", nullable=False, index=True)
    official_careers_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    primary_domain: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    aliases: Mapped[list["EmployerAliasModel"]] = relationship(
        "EmployerAliasModel", back_populates="employer", cascade="all, delete-orphan"
    )
    verified_domains: Mapped[list["EmployerVerifiedDomainModel"]] = relationship(
        "EmployerVerifiedDomainModel", back_populates="employer", cascade="all, delete-orphan"
    )
    provider_boards: Mapped[list["EmployerProviderBoardModel"]] = relationship(
        "EmployerProviderBoardModel", back_populates="employer", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["EmployerIdentityDecisionModel"]] = relationship(
        "EmployerIdentityDecisionModel", back_populates="employer", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["CanonicalJobModel"]] = relationship(
        "CanonicalJobModel", back_populates="employer"
    )


class EmployerAliasModel(Base):
    __tablename__ = "employer_aliases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alias: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    normalized_alias: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), default="trading_name", nullable=False)
    source_evidence: Mapped[str] = mapped_column(String(256), default="discovery_observation", nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    employer: Mapped["CanonicalEmployerModel"] = relationship("CanonicalEmployerModel", back_populates="aliases")


class EmployerVerifiedDomainModel(Base):
    __tablename__ = "employer_verified_domains"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_method: Mapped[str] = mapped_column(String(64), default="careers_url", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    employer: Mapped["CanonicalEmployerModel"] = relationship("CanonicalEmployerModel", back_populates="verified_domains")


class EmployerProviderBoardModel(Base):
    __tablename__ = "employer_provider_boards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    board_token: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    board_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    employer: Mapped["CanonicalEmployerModel"] = relationship("CanonicalEmployerModel", back_populates="provider_boards")


class EmployerRelationshipModel(Base):
    __tablename__ = "employer_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    parent_employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    child_employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(64), default="subsidiary", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class EmployerIdentityDecisionModel(Base):
    __tablename__ = "employer_identity_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    employer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_name: Mapped[str] = mapped_column(String(256), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    decided_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    employer: Mapped["CanonicalEmployerModel"] = relationship("CanonicalEmployerModel", back_populates="decisions")


class CanonicalJobModel(Base):
    __tablename__ = "canonical_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    employer_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("canonical_employers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    display_title: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    normalized_title: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    requisition_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    employment_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location_summary: Mapped[str | None] = mapped_column(String(256), nullable=True)
    work_arrangement: Mapped[str | None] = mapped_column(String(32), nullable=True)  # remote, hybrid, onsite, flexible
    description_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    compensation_summary: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_observed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    last_verified_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    source_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    identity_status: Mapped[str] = mapped_column(String(32), default="probable", nullable=False, index=True)
    conflict_state: Mapped[str] = mapped_column(String(32), default="no_conflict", nullable=False)
    primary_source_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    primary_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_evergreen: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_repost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    employer: Mapped["CanonicalEmployerModel | None"] = relationship("CanonicalEmployerModel", back_populates="jobs")
    source_links: Mapped[list["CanonicalJobSourceLinkModel"]] = relationship(
        "CanonicalJobSourceLinkModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )
    locations: Mapped[list["CanonicalJobLocationModel"]] = relationship(
        "CanonicalJobLocationModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )
    identifiers: Mapped[list["CanonicalJobIdentifierModel"]] = relationship(
        "CanonicalJobIdentifierModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )
    field_candidates: Mapped[list["CanonicalJobFieldCandidateModel"]] = relationship(
        "CanonicalJobFieldCandidateModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )
    conflicts: Mapped[list["CanonicalJobConflictModel"]] = relationship(
        "CanonicalJobConflictModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )
    versions: Mapped[list["CanonicalJobVersionModel"]] = relationship(
        "CanonicalJobVersionModel", back_populates="canonical_job", cascade="all, delete-orphan"
    )


class CanonicalJobSourceLinkModel(Base):
    __tablename__ = "canonical_job_source_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_listings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_observation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    native_posting_id: Mapped[str] = mapped_column(String(128), nullable=False)
    original_url: Mapped[str] = mapped_column(String(512), nullable=False)
    application_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    association_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    decision_method: Mapped[str] = mapped_column(String(64), default="exact_rule", nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="source_links")


class CanonicalJobLocationModel(Base):
    __tablename__ = "canonical_job_locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
    city: Mapped[str | None] = mapped_column(String(64), nullable=True)
    office: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    workplace_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="locations")


class CanonicalJobIdentifierModel(Base):
    __tablename__ = "canonical_job_identifiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    id_type: Mapped[str] = mapped_column(String(32), nullable=False)  # requisition_id, provider_posting_id, etc.
    raw_id: Mapped[str] = mapped_column(String(128), nullable=False)
    normalized_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="identifiers")


class CanonicalJobFieldCandidateModel(Base):
    __tablename__ = "canonical_job_field_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_link_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_job_source_links.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    candidate_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    candidate_value_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="field_candidates")


class CanonicalJobConflictModel(Base):
    __tablename__ = "canonical_job_conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False, index=True)
    source_values_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="conflicts")


class CanonicalJobRelationshipModel(Base):
    __tablename__ = "canonical_job_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    related_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class CanonicalJobVersionModel(Base):
    __tablename__ = "canonical_job_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    canonical_job: Mapped["CanonicalJobModel"] = relationship("CanonicalJobModel", back_populates="versions")


class CanonicalJobAliasModel(Base):
    __tablename__ = "canonical_job_aliases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    alias_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    target_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class JobDuplicateCandidateModel(Base):
    __tablename__ = "job_duplicate_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    left_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    right_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False, index=True)
    similarity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    matching_factors_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    contradictions_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    recommended_action: Mapped[str] = mapped_column(String(32), default="review", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    review_requests: Mapped[list["JobDuplicateReviewRequestModel"]] = relationship(
        "JobDuplicateReviewRequestModel", back_populates="candidate", cascade="all, delete-orphan"
    )


class JobDuplicateDecisionModel(Base):
    __tablename__ = "job_duplicate_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    candidate_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_duplicate_candidates.id", ondelete="SET NULL"), nullable=True, index=True
    )
    left_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    right_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    decided_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decision_evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class JobDuplicateReviewRequestModel(Base):
    __tablename__ = "job_duplicate_review_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    candidate_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("job_duplicate_candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    candidate: Mapped["JobDuplicateCandidateModel"] = relationship("JobDuplicateCandidateModel", back_populates="review_requests")


class JobMergeOperationModel(Base):
    __tablename__ = "job_merge_operations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    surviving_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    superseded_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system_auto", nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    merge_plan_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class JobSplitOperationModel(Base):
    __tablename__ = "job_split_operations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    original_merge_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("job_merge_operations.id", ondelete="SET NULL"), nullable=True
    )
    source_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    resulting_job_ids_json: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    actor: Mapped[str] = mapped_column(String(64), default="user_manual", nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    affected_sources_json: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AggregationTaskModel(Base):
    __tablename__ = "aggregation_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_type: Mapped[str] = mapped_column(String(32), default="incremental", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    observations_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    observations_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    canonical_jobs_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    canonical_jobs_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    merges_performed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reviews_queued: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflicts_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AggregationCheckpointModel(Base):
    __tablename__ = "aggregation_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("aggregation_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    last_processed_observation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    state_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class AggregationErrorModel(Base):
    __tablename__ = "aggregation_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("aggregation_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AggregationOutboxEventModel(Base):
    __tablename__ = "aggregation_outbox_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AggregationSettingsModel(Base):
    __tablename__ = "aggregation_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    auto_merge_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_similarity_for_candidate: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    min_similarity_for_auto_merge: Mapped[float] = mapped_column(Float, default=0.92, nullable=False)
    require_same_requisition: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_ai_assisted_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    batch_size: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    worker_concurrency: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# =============================================================================
# Stage 31: Autonomous Job Application Preparation & Workflow Models
# =============================================================================

class ApplicationIntentModel(Base):
    __tablename__ = "application_intents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_snapshot_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_job_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    career_strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    policy_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    opportunity_queue_ref: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    job_intelligence_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    match_evaluation_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    recruitment_cycle_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preparation_mode: Mapped[str] = mapped_column(String(32), default="autonomous", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="created", nullable=False, index=True)
    active_dossier_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active_plan_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    versions: Mapped[list["ApplicationIntentVersionModel"]] = relationship(
        "ApplicationIntentVersionModel", back_populates="intent", cascade="all, delete-orphan"
    )
    strategy_links: Mapped[list["ApplicationIntentStrategyLinkModel"]] = relationship(
        "ApplicationIntentStrategyLinkModel", back_populates="intent", cascade="all, delete-orphan"
    )
    tasks: Mapped[list["ApplicationPreparationTaskModel"]] = relationship(
        "ApplicationPreparationTaskModel", back_populates="intent", cascade="all, delete-orphan"
    )
    dossiers: Mapped[list["ApplicationDossierModel"]] = relationship(
        "ApplicationDossierModel", back_populates="intent", cascade="all, delete-orphan"
    )
    plans: Mapped[list["ApplicationWorkflowPlanModel"]] = relationship(
        "ApplicationWorkflowPlanModel", back_populates="intent", cascade="all, delete-orphan"
    )
    approvals: Mapped[list["ApplicationApprovalRequirementModel"]] = relationship(
        "ApplicationApprovalRequirementModel", back_populates="intent", cascade="all, delete-orphan"
    )


class ApplicationIntentVersionModel(Base):
    __tablename__ = "application_intent_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="versions")


class ApplicationIntentJobLinkModel(Base):
    __tablename__ = "application_intent_job_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(32), default="primary", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationIntentStrategyLinkModel(Base):
    __tablename__ = "application_intent_strategy_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    career_strategy_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    priority_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="strategy_links")


class ApplicationPreparationTaskModel(Base):
    __tablename__ = "application_preparation_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    task_type: Mapped[str] = mapped_column(String(48), default="dossier_assembly", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    current_step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_checkpoint_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="tasks")
    checkpoints: Mapped[list["ApplicationPreparationCheckpointModel"]] = relationship(
        "ApplicationPreparationCheckpointModel", back_populates="task", cascade="all, delete-orphan"
    )


class ApplicationPreparationCheckpointModel(Base):
    __tablename__ = "application_preparation_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_preparation_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_name: Mapped[str] = mapped_column(String(64), nullable=False)
    state_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    task: Mapped["ApplicationPreparationTaskModel"] = relationship(
        "ApplicationPreparationTaskModel", back_populates="checkpoints"
    )


class ApplicationDossierModel(Base):
    __tablename__ = "application_dossiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    applicant_snapshot_ref: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    canonical_job_ref: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    destination_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_destination_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    selected_resume_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    selected_resume_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    selected_resume_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    selected_cover_letter_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    selected_cover_letter_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    portfolio_links_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    export_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="dossiers")
    versions: Mapped[list["ApplicationDossierVersionModel"]] = relationship(
        "ApplicationDossierVersionModel", back_populates="dossier", cascade="all, delete-orphan"
    )
    requirements: Mapped[list["ApplicationDossierRequirementModel"]] = relationship(
        "ApplicationDossierRequirementModel", back_populates="dossier", cascade="all, delete-orphan"
    )
    document_manifest: Mapped["ApplicationDocumentManifestModel | None"] = relationship(
        "ApplicationDocumentManifestModel", back_populates="dossier", uselist=False, cascade="all, delete-orphan"
    )
    answer_manifest: Mapped["ApplicationAnswerManifestModel | None"] = relationship(
        "ApplicationAnswerManifestModel", back_populates="dossier", uselist=False, cascade="all, delete-orphan"
    )


class ApplicationDossierVersionModel(Base):
    __tablename__ = "application_dossier_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    manifest_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    change_description: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    dossier: Mapped["ApplicationDossierModel"] = relationship("ApplicationDossierModel", back_populates="versions")


class ApplicationDossierRequirementModel(Base):
    __tablename__ = "application_dossier_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requirement_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fulfillment_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    evidence_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    dossier: Mapped["ApplicationDossierModel"] = relationship("ApplicationDossierModel", back_populates="requirements")


class ApplicationDocumentManifestModel(Base):
    __tablename__ = "application_document_manifests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    total_documents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_missing_mandatory: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    dossier: Mapped["ApplicationDossierModel"] = relationship("ApplicationDossierModel", back_populates="document_manifest")
    items: Mapped[list["ApplicationDocumentManifestItemModel"]] = relationship(
        "ApplicationDocumentManifestItemModel", back_populates="manifest", cascade="all, delete-orphan"
    )


class ApplicationDocumentManifestItemModel(Base):
    __tablename__ = "application_document_manifest_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    manifest_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_document_manifests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    artifact_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    artifact_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    filename: Mapped[str] = mapped_column(String(256), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    privacy_classification: Mapped[str] = mapped_column(String(32), default="applicant_private", nullable=False)
    approval_state: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)
    future_upload_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)
    validation_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    manifest: Mapped["ApplicationDocumentManifestModel"] = relationship(
        "ApplicationDocumentManifestModel", back_populates="items"
    )


class ApplicationAnswerManifestModel(Base):
    __tablename__ = "application_answer_manifests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    total_answers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    has_unresolved_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_missing_facts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    dossier: Mapped["ApplicationDossierModel"] = relationship("ApplicationDossierModel", back_populates="answer_manifest")
    items: Mapped[list["ApplicationAnswerManifestItemModel"]] = relationship(
        "ApplicationAnswerManifestItemModel", back_populates="manifest", cascade="all, delete-orphan"
    )


class ApplicationAnswerManifestItemModel(Base):
    __tablename__ = "application_answer_manifest_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    manifest_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_answer_manifests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_source: Mapped[str] = mapped_column(String(32), default="profile", nullable=False)
    provenance_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)
    readiness_state: Mapped[str] = mapped_column(String(32), default="approved_reusable", nullable=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sensitivity_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    manifest: Mapped["ApplicationAnswerManifestModel"] = relationship(
        "ApplicationAnswerManifestModel", back_populates="items"
    )


class ApplicationPreflightReportModel(Base):
    __tablename__ = "application_preflight_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_result: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    checks_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    blocking_reasons_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationReadinessEvaluationModel(Base):
    __tablename__ = "application_readiness_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    readiness_state: Mapped[str] = mapped_column(String(48), nullable=False)
    local_preparation_ready: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dossier_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    plan_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    required_reviews_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    future_capabilities_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    future_action_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    checks: Mapped[list["ApplicationReadinessCheckModel"]] = relationship(
        "ApplicationReadinessCheckModel", back_populates="evaluation", cascade="all, delete-orphan"
    )


class ApplicationReadinessCheckModel(Base):
    __tablename__ = "application_readiness_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evaluation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_readiness_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_source: Mapped[str | None] = mapped_column(String(256), nullable=True)
    resolution_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    evaluation: Mapped["ApplicationReadinessEvaluationModel"] = relationship(
        "ApplicationReadinessEvaluationModel", back_populates="checks"
    )


class ApplicationWorkflowPlanModel(Base):
    __tablename__ = "application_workflow_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    plan_status: Mapped[str] = mapped_column(String(32), default="plan_ready", nullable=False, index=True)
    total_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_local_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    validation_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="plans")
    steps: Mapped[list["ApplicationWorkflowStepModel"]] = relationship(
        "ApplicationWorkflowStepModel", back_populates="plan", cascade="all, delete-orphan", lazy="selectin"
    )
    versions: Mapped[list["ApplicationWorkflowPlanVersionModel"]] = relationship(
        "ApplicationWorkflowPlanVersionModel", back_populates="plan", cascade="all, delete-orphan"
    )


class ApplicationWorkflowPlanVersionModel(Base):
    __tablename__ = "application_workflow_plan_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    step_graph_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    plan: Mapped["ApplicationWorkflowPlanModel"] = relationship(
        "ApplicationWorkflowPlanModel", back_populates="versions"
    )


class ApplicationWorkflowStepModel(Base):
    __tablename__ = "application_workflow_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    step_title: Mapped[str] = mapped_column(String(128), nullable=False)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False)
    capability_availability: Mapped[str] = mapped_column(String(32), default="implemented", nullable=False)
    side_effect_class: Mapped[str] = mapped_column(String(32), default="local_computation", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    output_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    plan: Mapped["ApplicationWorkflowPlanModel"] = relationship("ApplicationWorkflowPlanModel", back_populates="steps")
    dependencies: Mapped[list["ApplicationStepDependencyModel"]] = relationship(
        "ApplicationStepDependencyModel",
        foreign_keys="[ApplicationStepDependencyModel.step_id]",
        back_populates="step",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    attempts: Mapped[list["ApplicationStepAttemptModel"]] = relationship(
        "ApplicationStepAttemptModel", back_populates="step", cascade="all, delete-orphan"
    )
    checkpoints: Mapped[list["ApplicationStepCheckpointModel"]] = relationship(
        "ApplicationStepCheckpointModel", back_populates="step", cascade="all, delete-orphan"
    )


class ApplicationStepDependencyModel(Base):
    __tablename__ = "application_step_dependencies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    depends_on_step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dependency_type: Mapped[str] = mapped_column(String(16), default="hard", nullable=False)

    step: Mapped["ApplicationWorkflowStepModel"] = relationship(
        "ApplicationWorkflowStepModel", foreign_keys=[step_id], back_populates="dependencies"
    )


class ApplicationStepAttemptModel(Base):
    __tablename__ = "application_step_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    step: Mapped["ApplicationWorkflowStepModel"] = relationship("ApplicationWorkflowStepModel", back_populates="attempts")


class ApplicationStepCheckpointModel(Base):
    __tablename__ = "application_step_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    state_data_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    step: Mapped["ApplicationWorkflowStepModel"] = relationship("ApplicationWorkflowStepModel", back_populates="checkpoints")


class ApplicationApprovalRequirementModel(Base):
    __tablename__ = "application_approval_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    gate_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    decision_actor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intent: Mapped["ApplicationIntentModel"] = relationship("ApplicationIntentModel", back_populates="approvals")


class ApplicationApprovalLinkModel(Base):
    __tablename__ = "application_approval_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    approval_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_approval_requirements.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )


class ApplicationPreparationReservationModel(Base):
    __tablename__ = "application_preparation_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    units_reserved: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationPreparationEventModel(Base):
    __tablename__ = "application_preparation_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationPreparationErrorModel(Base):
    __tablename__ = "application_preparation_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    step_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_category: Mapped[str] = mapped_column(String(48), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_recoverable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationPreparationAuditEventModel(Base):
    __tablename__ = "application_preparation_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationPreparationSettingsModel(Base):
    __tablename__ = "application_preparation_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    auto_prepare_eligible_jobs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_active_preparations: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_daily_preparations: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    require_manual_resume_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    require_manual_cover_letter_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_export_packages: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# Stage 32: Intelligent Application Form Understanding & Mapping Models
# ---------------------------------------------------------------------------


class ApplicationPortalModel(Base):
    __tablename__ = "application_portals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    support_category: Mapped[str] = mapped_column(String(48), default="generic_inspectable", nullable=False)
    host_patterns_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    supported_observation_methods_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    known_form_patterns_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    auth_requirement: Mapped[str] = mapped_column(String(48), default="publicly_accessible", nullable=False)
    navigation_limitations_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    supported_field_types_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    unsupported_behaviors_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    tested_form_versions_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    versions: Mapped[list["ApplicationPortalVersionModel"]] = relationship(
        "ApplicationPortalVersionModel", back_populates="portal", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationPortalVersionModel(Base):
    __tablename__ = "application_portal_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    portal_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("application_portals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    capabilities_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    change_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    portal: Mapped["ApplicationPortalModel"] = relationship("ApplicationPortalModel", back_populates="versions")


class ApplicationFormSessionModel(Base):
    __tablename__ = "application_form_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    portal_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("application_portals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    browser_session_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    tab_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    origin: Mapped[str] = mapped_column(String(256), nullable=False)
    current_url: Mapped[str] = mapped_column(Text, nullable=False)
    inspection_mode: Mapped[str] = mapped_column(String(32), default="hybrid", nullable=False)
    auth_state: Mapped[str] = mapped_column(String(48), default="publicly_accessible", nullable=False)
    current_step_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    observation_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    authorization_grant_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(48), default="created", nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    inspections: Mapped[list["ApplicationFormInspectionModel"]] = relationship(
        "ApplicationFormInspectionModel", back_populates="session", cascade="all, delete-orphan"
    )


class ApplicationFormInspectionModel(Base):
    __tablename__ = "application_form_inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dossier_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    form_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    inspection_mode: Mapped[str] = mapped_column(String(32), default="hybrid", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="created", nullable=False, index=True)
    coverage_state: Mapped[str] = mapped_column(String(48), default="additional_steps_unknown", nullable=False)
    readiness_state: Mapped[str] = mapped_column(String(48), default="not_ready", nullable=False)
    active_snapshot_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    total_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    required_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mapped_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sensitive_questions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflicts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unknown_controls_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completion_executed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    session: Mapped["ApplicationFormSessionModel"] = relationship(
        "ApplicationFormSessionModel", back_populates="inspections"
    )
    snapshots: Mapped[list["ApplicationFormSnapshotModel"]] = relationship(
        "ApplicationFormSnapshotModel", back_populates="inspection", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationFormSnapshotModel(Base):
    __tablename__ = "application_form_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    form_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    page_url: Mapped[str] = mapped_column(Text, nullable=False)
    page_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    current_step_key: Mapped[str] = mapped_column(String(64), default="step_1", nullable=False)
    form_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    coverage_state: Mapped[str] = mapped_column(String(48), default="current_step_inspected", nullable=False)
    inspector_version: Mapped[str] = mapped_column(String(32), default="32.1.0", nullable=False)
    locator_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    submission_boundary_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submission_control_text: Mapped[str | None] = mapped_column(String(128), nullable=True)
    autosave_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    autosave_signals_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    iframe_inventory_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    shadow_dom_inventory_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    viewport_metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    limitations_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    observation_timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    inspection: Mapped["ApplicationFormInspectionModel"] = relationship(
        "ApplicationFormInspectionModel", back_populates="snapshots"
    )
    steps: Mapped[list["ApplicationFormStepModel"]] = relationship(
        "ApplicationFormStepModel", back_populates="snapshot", cascade="all, delete-orphan", lazy="selectin"
    )
    fields: Mapped[list["ApplicationFormFieldModel"]] = relationship(
        "ApplicationFormFieldModel", back_populates="snapshot", cascade="all, delete-orphan", lazy="selectin"
    )
    conditions: Mapped[list["ApplicationFormConditionModel"]] = relationship(
        "ApplicationFormConditionModel", back_populates="snapshot", cascade="all, delete-orphan", lazy="selectin"
    )
    versions: Mapped[list["ApplicationFormVersionModel"]] = relationship(
        "ApplicationFormVersionModel", back_populates="snapshot", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationFormVersionModel(Base):
    __tablename__ = "application_form_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    form_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    diff_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    change_reason: Mapped[str] = mapped_column(Text, default="Initial form observation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    snapshot: Mapped["ApplicationFormSnapshotModel"] = relationship(
        "ApplicationFormSnapshotModel", back_populates="versions"
    )


class ApplicationFormStepModel(Base):
    __tablename__ = "application_form_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    step_name: Mapped[str] = mapped_column(String(128), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_observed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_review_step: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_submission_boundary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exploration_restricted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    navigation_controls_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    completion_dependencies_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    sections_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    snapshot: Mapped["ApplicationFormSnapshotModel"] = relationship(
        "ApplicationFormSnapshotModel", back_populates="steps"
    )


class ApplicationFormStepRelationshipModel(Base):
    __tablename__ = "application_form_step_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_steps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_step_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("application_form_steps.id", ondelete="CASCADE"), nullable=True, index=True
    )
    target_step_label: Mapped[str] = mapped_column(String(128), default="Unknown Next Step", nullable=False)
    edge_type: Mapped[str] = mapped_column(String(32), default="next", nullable=False)
    is_observed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_inferred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trigger_control_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    side_effect_risk: Mapped[str] = mapped_column(String(48), default="unknown_risk", nullable=False)


class ApplicationFormFieldModel(Base):
    __tablename__ = "application_form_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("application_form_steps.id", ondelete="SET NULL"), nullable=True, index=True
    )
    field_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    section_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    field_group: Mapped[str | None] = mapped_column(String(128), nullable=True)
    original_tag: Mapped[str] = mapped_column(String(32), nullable=False)
    control_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    semantic_category: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    accessible_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    requiredness: Mapped[str] = mapped_column(String(48), default="unknown", nullable=False)
    hybrid_confidence: Mapped[str] = mapped_column(String(48), default="not_recognized", nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_conditional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_legal_attestation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_voluntary_disclosure: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_submission_control: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    side_effect_risk: Mapped[str] = mapped_column(String(48), default="pure_observation", nullable=False)
    is_in_shadow_dom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    shadow_host_accessible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    iframe_origin: Mapped[str | None] = mapped_column(String(256), nullable=True)
    iframe_accessible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    dom_attributes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    limitations_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    snapshot: Mapped["ApplicationFormSnapshotModel"] = relationship(
        "ApplicationFormSnapshotModel", back_populates="fields"
    )
    labels: Mapped[list["ApplicationFormFieldLabelModel"]] = relationship(
        "ApplicationFormFieldLabelModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    options: Mapped[list["ApplicationFormFieldOptionModel"]] = relationship(
        "ApplicationFormFieldOptionModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    validation_rules: Mapped[list["ApplicationFormValidationRuleModel"]] = relationship(
        "ApplicationFormValidationRuleModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    locators: Mapped[list["ApplicationFormLocatorModel"]] = relationship(
        "ApplicationFormLocatorModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    visual_evidence: Mapped[list["ApplicationFormVisualEvidenceModel"]] = relationship(
        "ApplicationFormVisualEvidenceModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    structural_evidence: Mapped[list["ApplicationFormStructuralEvidenceModel"]] = relationship(
        "ApplicationFormStructuralEvidenceModel", back_populates="field", cascade="all, delete-orphan", lazy="selectin"
    )
    versions: Mapped[list["ApplicationFormFieldVersionModel"]] = relationship(
        "ApplicationFormFieldVersionModel", back_populates="field", cascade="all, delete-orphan"
    )


class ApplicationFormFieldVersionModel(Base):
    __tablename__ = "application_form_field_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    field_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    field: Mapped["ApplicationFormFieldModel"] = relationship("ApplicationFormFieldModel", back_populates="versions")


class ApplicationFormFieldLabelModel(Base):
    __tablename__ = "application_form_field_labels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resolution_source: Mapped[str] = mapped_column(String(48), nullable=False)
    label_text: Mapped[str] = mapped_column(Text, nullable=False)
    helper_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualifier_tokens_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    confidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    field: Mapped["ApplicationFormFieldModel"] = relationship("ApplicationFormFieldModel", back_populates="labels")


class ApplicationFormFieldOptionModel(Base):
    __tablename__ = "application_form_field_options"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    option_label: Mapped[str] = mapped_column(String(256), nullable=False)
    option_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    option_group: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    field: Mapped["ApplicationFormFieldModel"] = relationship("ApplicationFormFieldModel", back_populates="options")


class ApplicationFormValidationRuleModel(Base):
    __tablename__ = "application_form_validation_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_type: Mapped[str] = mapped_column(String(48), nullable=False)
    rule_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_attribute: Mapped[str] = mapped_column(String(64), nullable=False)
    error_message_template: Mapped[str | None] = mapped_column(Text, nullable=True)

    field: Mapped["ApplicationFormFieldModel"] = relationship(
        "ApplicationFormFieldModel", back_populates="validation_rules"
    )


class ApplicationFormConditionModel(Base):
    __tablename__ = "application_form_conditions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    predicate_operator: Mapped[str] = mapped_column(String(32), default="equals", nullable=False)
    expected_value_json: Mapped[Any] = mapped_column(JSON, nullable=True)
    effect_type: Mapped[str] = mapped_column(String(32), default="show_and_require", nullable=False)
    is_observed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(64), default="dom_attribute", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    snapshot: Mapped["ApplicationFormSnapshotModel"] = relationship(
        "ApplicationFormSnapshotModel", back_populates="conditions"
    )


class ApplicationFormDependencyEdgeModel(Base):
    __tablename__ = "application_form_dependency_edges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    condition_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_conditions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    controlling_field_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    dependent_field_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    edge_label: Mapped[str] = mapped_column(String(128), nullable=False)


class ApplicationFormLocatorModel(Base):
    __tablename__ = "application_form_locators"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    priority_rank: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    locator_strategy: Mapped[str] = mapped_column(String(48), nullable=False)
    locator_value: Mapped[str] = mapped_column(Text, nullable=False)
    frame_origin: Mapped[str | None] = mapped_column(String(256), nullable=True)
    shadow_host_chain_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    observation_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_state: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)
    match_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    field: Mapped["ApplicationFormFieldModel"] = relationship("ApplicationFormFieldModel", back_populates="locators")


class ApplicationFormVisualEvidenceModel(Base):
    __tablename__ = "application_form_visual_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    screenshot_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    redacted_screenshot_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    viewport_width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    viewport_height: Mapped[int] = mapped_column(Integer, default=800, nullable=False)
    device_pixel_ratio: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    zoom_level: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    scroll_x: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scroll_y: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    display_scale: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    bounding_box_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    normalized_box_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    visible_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    grounding_confidence: Mapped[str] = mapped_column(String(48), default="visually_supported", nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    observation_timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    field: Mapped["ApplicationFormFieldModel"] = relationship(
        "ApplicationFormFieldModel", back_populates="visual_evidence"
    )


class ApplicationFormStructuralEvidenceModel(Base):
    __tablename__ = "application_form_structural_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dom_tag: Mapped[str] = mapped_column(String(32), nullable=False)
    dom_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    dom_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    aria_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accessible_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    accessible_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    ax_required: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ax_disabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ax_checked: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ax_expanded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_contradiction: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contradiction_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_attributes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


    field: Mapped["ApplicationFormFieldModel"] = relationship(
        "ApplicationFormFieldModel", back_populates="structural_evidence"
    )


class ApplicationFormQuestionClassificationModel(Base):
    __tablename__ = "application_form_question_classifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    qualifiers_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    experience_context: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_boolean_question: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duration_question: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reusable_match_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_assisted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormSensitiveQuestionModel(Base):
    __tablename__ = "application_form_sensitive_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensitivity_category: Mapped[str] = mapped_column(String(64), nullable=False)
    is_voluntary_disclosure: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_legal_attestation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_fill_blocked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_explicit_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    legal_notice_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_gate_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    resolution_status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormFieldMappingModel(Base):
    __tablename__ = "application_form_field_mappings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    mapping_type: Mapped[str] = mapped_column(String(48), nullable=False)
    mapping_confidence: Mapped[str] = mapped_column(String(48), nullable=False)
    source_system: Mapped[str | None] = mapped_column(String(48), nullable=True)
    source_record_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    approved_answer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    artifact_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    selected_option_label: Mapped[str | None] = mapped_column(String(256), nullable=True)
    selected_option_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    redacted_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_ref_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_sensitive_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    never_filled_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    candidates: Mapped[list["ApplicationFormMappingCandidateModel"]] = relationship(
        "ApplicationFormMappingCandidateModel", back_populates="mapping", cascade="all, delete-orphan", lazy="selectin"
    )
    versions: Mapped[list["ApplicationFormMappingVersionModel"]] = relationship(
        "ApplicationFormMappingVersionModel", back_populates="mapping", cascade="all, delete-orphan"
    )


class ApplicationFormMappingCandidateModel(Base):
    __tablename__ = "application_form_mapping_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    mapping_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_field_mappings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_source: Mapped[str] = mapped_column(String(64), nullable=False)
    source_record_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    proposed_value_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_category: Mapped[str] = mapped_column(String(48), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    is_ai_suggested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_validation_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    mapping: Mapped["ApplicationFormFieldMappingModel"] = relationship(
        "ApplicationFormFieldMappingModel", back_populates="candidates"
    )


class ApplicationFormMappingVersionModel(Base):
    __tablename__ = "application_form_mapping_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    mapping_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_field_mappings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    mapping_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    changed_by: Mapped[str] = mapped_column(String(64), nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    mapping: Mapped["ApplicationFormFieldMappingModel"] = relationship(
        "ApplicationFormFieldMappingModel", back_populates="versions"
    )


class ApplicationFormMappingConflictModel(Base):
    __tablename__ = "application_form_mapping_conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    conflicting_sources_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    resolution_status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormMissingInformationModel(Base):
    __tablename__ = "application_form_missing_information"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    requiredness: Mapped[str] = mapped_column(String(48), nullable=False)
    expected_value_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_applicant_section: Mapped[str] = mapped_column(String(64), nullable=False)
    sensitivity_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    review_priority: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    suggested_resolution: Mapped[str] = mapped_column(Text, nullable=False)
    workflow_link_path: Mapped[str] = mapped_column(String(128), default="/recruitment/profile", nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormReviewRequestModel(Base):
    __tablename__ = "application_form_review_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    mapping_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    review_reason: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    reviewer_actor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormReadinessReportModel(Base):
    __tablename__ = "application_form_readiness_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    snapshot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspection_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    readiness_state: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    coverage_state: Mapped[str] = mapped_column(String(48), nullable=False)
    observed_step_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unobserved_steps_exist: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    total_observed_fields: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    required_observed_fields: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mapped_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_fields_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sensitive_questions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conditional_branches_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unknown_controls_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locators_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    outstanding_reviews_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blockers_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    stage33_handoff_contract_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    submission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completion_executed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormInspectionTaskModel(Base):
    __tablename__ = "application_form_inspection_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_type: Mapped[str] = mapped_column(String(64), default="hybrid_form_inspection", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    current_milestone: Mapped[str] = mapped_column(String(64), default="created", nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormCheckpointModel(Base):
    __tablename__ = "application_form_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_form_inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    state_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_recoverable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormErrorModel(Base):
    __tablename__ = "application_form_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_recoverable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormAuditEventModel(Base):
    __tablename__ = "application_form_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    inspection_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationFormIntelligenceSettingsModel(Base):
    __tablename__ = "application_form_intelligence_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    default_inspection_mode: Mapped[str] = mapped_column(String(32), default="hybrid", nullable=False)
    enable_visual_fallback: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_ai_field_classification: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    screenshot_retention_hours: Mapped[int] = mapped_column(Integer, default=48, nullable=False)
    redact_sensitive_screenshots: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    passive_portal_mode_enforced: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_steps_per_fixture_exploration: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# Stage 33: Autonomous Job Application Form Completion Engine (25 Tables)
# ---------------------------------------------------------------------------


class ApplicationCompletionSessionModel(Base):
    __tablename__ = "application_completion_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[str] = mapped_column(String(64), default="default_user", nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    applicant_snapshot_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    dossier_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_dossiers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dossier_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    canonical_job_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    canonical_job_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    employer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    employer_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    form_inspection_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("application_form_inspections.id", ondelete="SET NULL"), nullable=True
    )
    form_snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    portal_origin: Mapped[str] = mapped_column(String(512), nullable=False)
    approved_destination_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    current_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    authorization_grant_refs_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    browser_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    tab_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    active_plan_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active_plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    current_step_key: Mapped[str] = mapped_column(String(128), default="step_1", nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(32), default="hybrid", nullable=False)
    state: Mapped[str] = mapped_column(String(48), default="created", nullable=False, index=True)
    auth_state: Mapped[str] = mapped_column(String(48), default="publicly_accessible", nullable=False)
    is_fixture_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_verified_observation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_checkpoint_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    fields_filled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fields_verified_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attachments_verified_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pending_reviews_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    submission_boundary_locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    submitted_in_stage33: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ready_for_stage34_handoff: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    versions: Mapped[list["ApplicationCompletionSessionVersionModel"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin"
    )
    execution_plans: Mapped[list["ApplicationCompletionExecutionPlanModel"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin"
    )
    field_actions: Mapped[list["ApplicationCompletionFieldActionModel"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin"
    )
    attachments: Mapped[list["ApplicationCompletionDocumentAttachmentModel"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin"
    )
    checkpoints: Mapped[list["ApplicationCompletionCheckpointModel"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationCompletionSessionVersionModel(Base):
    __tablename__ = "application_completion_session_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(48), nullable=False)
    dossier_version: Mapped[int] = mapped_column(Integer, nullable=False)
    form_version: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    session: Mapped["ApplicationCompletionSessionModel"] = relationship(back_populates="versions")


class ApplicationCompletionExecutionPlanModel(Base):
    __tablename__ = "application_completion_execution_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    form_snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    total_steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="compiled", nullable=False)
    submission_excluded: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    plan_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    session: Mapped["ApplicationCompletionSessionModel"] = relationship(back_populates="execution_plans")
    steps: Mapped[list["ApplicationCompletionPlanStepModel"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationCompletionPlanStepModel(Base):
    __tablename__ = "application_completion_plan_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_execution_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    field_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action_category: Mapped[str] = mapped_column(String(64), nullable=False)
    capability_id: Mapped[str] = mapped_column(String(96), nullable=False)
    expected_control_type: Mapped[str] = mapped_column(String(48), nullable=False)
    required_input_type: Mapped[str] = mapped_column(String(48), nullable=False)
    preferred_method: Mapped[str] = mapped_column(String(48), nullable=False)
    fallback_method: Mapped[str | None] = mapped_column(String(48), nullable=True)
    side_effect_type: Mapped[str] = mapped_column(String(48), nullable=False)
    preconditions_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    postconditions_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    retry_policy_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    verification_method: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    plan: Mapped["ApplicationCompletionExecutionPlanModel"] = relationship(back_populates="steps")


class ApplicationCompletionFieldActionModel(Base):
    __tablename__ = "application_completion_field_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_step_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    form_step_key: Mapped[str] = mapped_column(String(128), default="step_1", nullable=False)
    field_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_key: Mapped[str] = mapped_column(String(128), nullable=False)
    field_label: Mapped[str] = mapped_column(String(512), nullable=False)
    control_type: Mapped[str] = mapped_column(String(48), nullable=False)
    semantic_category: Mapped[str] = mapped_column(String(64), nullable=False)
    capability_id: Mapped[str] = mapped_column(String(96), nullable=False)
    value_source_system: Mapped[str] = mapped_column(String(64), nullable=False)
    value_source_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    data_classification: Mapped[str] = mapped_column(String(48), default="applicant_factual", nullable=False)
    redacted_value_preview: Mapped[str | None] = mapped_column(String(256), nullable=True)
    value_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    locator_candidates_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    selected_locator: Mapped[str | None] = mapped_column(String(512), nullable=True)
    execution_method: Mapped[str] = mapped_column(String(48), default="dom_structural", nullable=False)
    side_effect_type: Mapped[str] = mapped_column(String(48), default="browser_local_input", nullable=False)
    authorization_grant_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    verification_state: Mapped[str] = mapped_column(String(48), default="unknown", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    session: Mapped["ApplicationCompletionSessionModel"] = relationship(back_populates="field_actions")
    attempts: Mapped[list["ApplicationCompletionFieldAttemptModel"]] = relationship(
        back_populates="field_action", cascade="all, delete-orphan", lazy="selectin"
    )
    verifications: Mapped[list["ApplicationCompletionFieldVerificationModel"]] = relationship(
        back_populates="field_action", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationCompletionFieldAttemptModel(Base):
    __tablename__ = "application_completion_field_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_action_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_field_actions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    execution_method: Mapped[str] = mapped_column(String(48), nullable=False)
    locator_used: Mapped[str | None] = mapped_column(String(512), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    field_action: Mapped["ApplicationCompletionFieldActionModel"] = relationship(back_populates="attempts")


class ApplicationCompletionFieldVerificationModel(Base):
    __tablename__ = "application_completion_field_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    field_action_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_field_actions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    verification_method: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_state: Mapped[str] = mapped_column(String(48), nullable=False)
    expected_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    observed_redacted_preview: Mapped[str | None] = mapped_column(String(256), nullable=True)
    still_attached: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    visible_errors_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    screenshot_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    field_action: Mapped["ApplicationCompletionFieldActionModel"] = relationship(back_populates="verifications")


class ApplicationCompletionSelectionActionModel(Base):
    __tablename__ = "application_completion_selection_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_action_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    control_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    available_options_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    selected_option_label: Mapped[str | None] = mapped_column(String(256), nullable=True)
    selected_option_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    verified_selected_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    triggers_autosave: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionTextAnswerModel(Base):
    __tablename__ = "application_completion_text_answers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_action_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    approved_answer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    answer_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    max_length_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entered_char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    truncated_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    readback_matched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_evidence_refs_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionDocumentAttachmentModel(Base):
    __tablename__ = "application_completion_document_attachments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field_action_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    field_id: Mapped[str] = mapped_column(String(36), nullable=False)
    document_type: Mapped[str] = mapped_column(String(48), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    filename: Mapped[str] = mapped_column(String(256), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(96), default="application/pdf", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expected_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actual_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    upload_status: Mapped[str] = mapped_column(String(48), default="pending", nullable=False, index=True)
    authorization_grant_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    session: Mapped["ApplicationCompletionSessionModel"] = relationship(back_populates="attachments")
    verifications: Mapped[list["ApplicationCompletionAttachmentVerificationModel"]] = relationship(
        back_populates="attachment", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationCompletionAttachmentVerificationModel(Base):
    __tablename__ = "application_completion_attachment_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    attachment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_document_attachments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    upload_state: Mapped[str] = mapped_column(String(48), nullable=False)
    observed_filename: Mapped[str | None] = mapped_column(String(256), nullable=True)
    portal_confirmation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    portal_token_or_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    visible_errors_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    screenshot_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    attachment: Mapped["ApplicationCompletionDocumentAttachmentModel"] = relationship(back_populates="verifications")


class ApplicationCompletionConditionalBranchModel(Base):
    __tablename__ = "application_completion_conditional_branches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger_field_id: Mapped[str] = mapped_column(String(36), nullable=False)
    trigger_question: Mapped[str] = mapped_column(String(512), nullable=False)
    approved_trigger_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    previous_snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False)
    new_snapshot_id: Mapped[str] = mapped_column(String(36), nullable=False)
    revealed_field_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    sensitive_reevaluation_triggered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="observed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionNavigationActionModel(Base):
    __tablename__ = "application_completion_navigation_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    to_step_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    control_label: Mapped[str] = mapped_column(String(256), nullable=False)
    locator_used: Mapped[str] = mapped_column(String(512), nullable=False)
    side_effect_type: Mapped[str] = mapped_column(String(48), nullable=False)
    is_submission_boundary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_ambiguous_boundary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    blocked_by_guard: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    authorization_grant_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionValidationResultModel(Base):
    __tablename__ = "application_completion_validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    field_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_category: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_error_message: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(48), default="dom_validation", nullable=False)
    is_correctable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    correction_attempted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionReviewRequestModel(Base):
    __tablename__ = "application_completion_review_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_action_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    field_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    review_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="high", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    requested_value_preview: Mapped[str | None] = mapped_column(String(256), nullable=True)
    resolved_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_actor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionSensitiveApprovalModel(Base):
    __tablename__ = "application_completion_sensitive_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_id: Mapped[str] = mapped_column(String(36), nullable=False)
    sensitivity_category: Mapped[str] = mapped_column(String(64), nullable=False)
    statement_text: Mapped[str] = mapped_column(Text, nullable=False)
    statement_version_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_action_value: Mapped[str | None] = mapped_column(String(256), nullable=True)
    authorization_scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    decision: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionSideEffectModel(Base):
    __tablename__ = "application_completion_side_effects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    form_step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    field_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    side_effect_classification: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    authorization_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), default="attempted", nullable=False, index=True)
    verification_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_state: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ApplicationCompletionCheckpointModel(Base):
    __tablename__ = "application_completion_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    current_step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    form_schema_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    completed_action_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    field_verifications_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    attachment_states_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    outstanding_reviews_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    side_effect_refs_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    authorization_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    session: Mapped["ApplicationCompletionSessionModel"] = relationship(back_populates="checkpoints")


class ApplicationCompletionRecoveryEventModel(Base):
    __tablename__ = "application_completion_recovery_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checkpoint_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    failure_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reconciliation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    reconciled_unknown_outcomes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resumed_from_step: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionPreSubmissionReportModel(Base):
    __tablename__ = "application_completion_pre_submission_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    dossier_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    current_portal_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    current_step_key: Mapped[str] = mapped_column(String(128), nullable=False)
    readiness_state: Mapped[str] = mapped_column(String(48), nullable=False)
    fields_verified_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fields_incomplete_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploads_verified_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploads_incomplete_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outstanding_reviews_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unknown_outcomes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    submission_boundary_locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    submission_executed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    handoff_contract_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    checks: Mapped[list["ApplicationCompletionPreSubmissionCheckModel"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", lazy="selectin"
    )


class ApplicationCompletionPreSubmissionCheckModel(Base):
    __tablename__ = "application_completion_pre_submission_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_completion_pre_submission_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    check_number: Mapped[int] = mapped_column(Integer, nullable=False)
    check_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="blocking", nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)

    report: Mapped["ApplicationCompletionPreSubmissionReportModel"] = relationship(back_populates="checks")


class ApplicationCompletionWorkerLeaseModel(Base):
    __tablename__ = "application_completion_worker_leases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    owner_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    browser_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ApplicationCompletionErrorModel(Base):
    __tablename__ = "application_completion_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_recoverable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionAuditEventModel(Base):
    __tablename__ = "application_completion_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    session_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationCompletionSettingsModel(Base):
    __tablename__ = "application_completion_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    prefer_deterministic_dom: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_visual_fallback: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_concurrent_completions: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    capture_verification_screenshots: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    redact_sensitive_values: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_authorized_autosave: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    strict_submission_boundary_locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# =============================================================================
# Stage 34: Authorized Autonomous Job Application Submission Engine (24 Tables)
# =============================================================================


class ApplicationSubmissionIntentModel(Base):
    __tablename__ = "application_submission_intents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    application_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    completion_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    owner_id: Mapped[str] = mapped_column(String(64), default="default_user", nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    recruitment_cycle_ref: Mapped[str] = mapped_column(String(128), default="cycle_default", nullable=False)
    employer_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    employer_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    portal_id: Mapped[str] = mapped_column(String(64), default="portal_generic_html", nullable=False)
    portal_origin: Mapped[str] = mapped_column(String(256), nullable=False)
    approved_destination_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    dossier_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    dossier_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    form_snapshot_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), default="v1", nullable=False)
    career_strategy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duplicate_protection_key: Mapped[str] = mapped_column(String(192), nullable=False, index=True)
    authorization_mode: Mapped[str] = mapped_column(String(48), default="manual_approval", nullable=False)
    authorization_state: Mapped[str] = mapped_column(String(48), default="unverified", nullable=False)
    submission_state: Mapped[str] = mapped_column(String(48), default="created", nullable=False, index=True)
    active_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    active_preflight_report_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active_reservation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    versions: Mapped[list["ApplicationSubmissionIntentVersionModel"]] = relationship(
        back_populates="intent", cascade="all, delete-orphan"
    )
    attempts: Mapped[list["ApplicationSubmissionAttemptModel"]] = relationship(
        back_populates="intent", cascade="all, delete-orphan"
    )


class ApplicationSubmissionIntentVersionModel(Base):
    __tablename__ = "application_submission_intent_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(48), nullable=True)
    to_state: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    intent: Mapped["ApplicationSubmissionIntentModel"] = relationship(back_populates="versions")


class ApplicationSubmissionPreflightReportModel(Base):
    __tablename__ = "application_submission_preflight_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    outcome: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    version_bindings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    blockers_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    passed_checks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_checks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_invalidated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invalidation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    checks: Mapped[list["ApplicationSubmissionPreflightCheckModel"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class ApplicationSubmissionPreflightCheckModel(Base):
    __tablename__ = "application_submission_preflight_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_preflight_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    check_number: Mapped[int] = mapped_column(Integer, nullable=False)
    check_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="blocking", nullable=False)
    outcome_code: Mapped[str] = mapped_column(String(48), default="passed", nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    report: Mapped["ApplicationSubmissionPreflightReportModel"] = relationship(back_populates="checks")


class ApplicationSubmissionAuthorizationLinkModel(Base):
    __tablename__ = "application_submission_authorization_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    employer_name: Mapped[str] = mapped_column(String(256), nullable=False)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False)
    portal_origin: Mapped[str] = mapped_column(String(256), nullable=False)
    dossier_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    authorization_mode: Mapped[str] = mapped_column(String(48), nullable=False)
    submission_action: Mapped[str] = mapped_column(String(64), default="application.submission.execute_authorized", nullable=False)
    grant_ref: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    sensitive_statement_hashes_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    decision: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionReservationModel(Base):
    __tablename__ = "application_submission_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    recruitment_cycle_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    duplicate_protection_key: Mapped[str] = mapped_column(String(192), nullable=False, unique=True, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    worker_id: Mapped[str] = mapped_column(String(64), default="application_agent", nullable=False)
    lease_token: Mapped[str] = mapped_column(String(64), nullable=False)
    authorization_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ApplicationSubmissionAttemptModel(Base):
    __tablename__ = "application_submission_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_intents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    retry_parent_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    employer_name: Mapped[str] = mapped_column(String(256), nullable=False)
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    browser_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    form_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    payload_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    grant_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    worker_lease_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    execution_method: Mapped[str] = mapped_column(String(48), default="browser_ui", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    provider_supports_idempotency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_state: Mapped[str] = mapped_column(String(48), default="reserved", nullable=False, index=True)
    dispatch_state: Mapped[str] = mapped_column(String(48), default="not_dispatched", nullable=False)
    outcome_classification: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    outcome_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmation_id_observed: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_historical_immutable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    intent: Mapped["ApplicationSubmissionIntentModel"] = relationship(back_populates="attempts")
    events: Mapped[list["ApplicationSubmissionAttemptEventModel"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )
    observations: Mapped[list["ApplicationSubmissionResponseObservationModel"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )
    evidences: Mapped[list["ApplicationSubmissionConfirmationEvidenceModel"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class ApplicationSubmissionAttemptEventModel(Base):
    __tablename__ = "application_submission_attempt_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    attempt_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    stage_label: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    attempt: Mapped["ApplicationSubmissionAttemptModel"] = relationship(back_populates="events")


class ApplicationSubmissionSideEffectModel(Base):
    __tablename__ = "application_submission_side_effects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    attempt_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    classification: Mapped[str] = mapped_column(String(64), default="external_submission", nullable=False)
    target_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    target_control_locator: Mapped[str] = mapped_column(String(256), nullable=False)
    authorization_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(48), default="attempted", nullable=False)
    verification_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ApplicationSubmissionResponseObservationModel(Base):
    __tablename__ = "application_submission_response_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    attempt_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observed_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    redirect_chain_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    confirmation_signal_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_error_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auth_challenge_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    access_rejected_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unconfirmed_redirect_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rate_limit_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    redacted_text_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    attempt: Mapped["ApplicationSubmissionAttemptModel"] = relationship(back_populates="observations")


class ApplicationSubmissionConfirmationEvidenceModel(Base):
    __tablename__ = "application_submission_confirmation_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    attempt_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    employer_name: Mapped[str] = mapped_column(String(256), nullable=False)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False)
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    authoritative_message: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    identifier_absent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    screenshot_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    evidence_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    verification_state: Mapped[str] = mapped_column(String(48), default="externally_verified", nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    attempt: Mapped["ApplicationSubmissionAttemptModel"] = relationship(back_populates="evidences")


class ApplicationSubmissionConfirmationIdentifierModel(Base):
    __tablename__ = "application_submission_confirmation_identifiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    evidence_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_confirmation_evidence.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    identifier_value: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    identifier_kind: Mapped[str] = mapped_column(String(64), default="application_confirmation_id", nullable=False)
    source_label: Mapped[str] = mapped_column(String(128), nullable=False)
    verified_not_job_posting_id: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionReceiptModel(Base):
    __tablename__ = "application_submission_receipts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    application_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    employer_name: Mapped[str] = mapped_column(String(256), nullable=False)
    portal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    confirmation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(36), nullable=True)
    document_versions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    verification_state: Mapped[str] = mapped_column(String(48), nullable=False)
    is_user_reported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    report_summary: Mapped[str] = mapped_column(Text, nullable=False)
    stage35_handoff_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionDuplicateCheckModel(Base):
    __tablename__ = "application_submission_duplicate_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    duplicate_protection_key: Mapped[str] = mapped_column(String(192), nullable=False)
    history_classification: Mapped[str] = mapped_column(String(64), nullable=False)
    has_duplicate_blocker: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    related_job_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    related_attempt_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionDuplicateRelationshipModel(Base):
    __tablename__ = "application_submission_duplicate_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    duplicate_check_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_duplicate_checks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False)
    related_canonical_job_id: Mapped[str] = mapped_column(String(64), nullable=False)
    relationship_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionBudgetReservationModel(Base):
    __tablename__ = "application_submission_budget_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    applicant_profile_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    career_strategy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    employer_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    platform_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    policy_reservation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="reserved", nullable=False, index=True)
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reserved_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ApplicationSubmissionReconciliationCaseModel(Base):
    __tablename__ = "application_submission_reconciliation_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    uncertainty_reason: Mapped[str] = mapped_column(Text, nullable=False)
    last_known_action: Mapped[str] = mapped_column(String(128), nullable=False)
    result_state: Mapped[str] = mapped_column(String(64), default="still_unknown", nullable=False, index=True)
    next_permitted_action: Mapped[str] = mapped_column(String(64), default="run_authorized_reconciliation", nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    checks: Mapped[list["ApplicationSubmissionReconciliationCheckModel"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )


class ApplicationSubmissionReconciliationCheckModel(Base):
    __tablename__ = "application_submission_reconciliation_checks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    reconciliation_case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_submission_reconciliation_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    check_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_status: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    checked_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    case: Mapped["ApplicationSubmissionReconciliationCaseModel"] = relationship(back_populates="checks")


class ApplicationSubmissionRecoveryCheckpointModel(Base):
    __tablename__ = "application_submission_recovery_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    milestone_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_index: Mapped[int] = mapped_column(Integer, nullable=False)
    submission_state: Mapped[str] = mapped_column(String(48), nullable=False)
    dispatch_state: Mapped[str] = mapped_column(String(48), nullable=False)
    state_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionWorkerLeaseModel(Base):
    __tablename__ = "application_submission_worker_leases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    owner_agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ApplicationSubmissionReviewRequestModel(Base):
    __tablename__ = "application_submission_review_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    review_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    scope_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    priority: Mapped[str] = mapped_column(String(16), default="high", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    reviewer_actor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionErrorModel(Base):
    __tablename__ = "application_submission_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_recoverable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionAuditEventModel(Base):
    __tablename__ = "application_submission_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    submission_intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class ApplicationSubmissionSettingsModel(Base):
    __tablename__ = "application_submission_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    default_autonomy_mode: Mapped[str] = mapped_column(String(48), default="manual_approval", nullable=False)
    max_daily_submissions: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    max_weekly_submissions: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    max_per_employer_period: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_per_platform_period: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    max_concurrent_submissions: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    preflight_ttl_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    capture_confirmation_screenshot: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    block_possible_duplicates: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_official_provider_api: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_explicit_legal_attestation_scope: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# Stage 35: Autonomous Application Tracking, Pipeline, Outcomes & Analytics
# ---------------------------------------------------------------------------


class RecruitmentApplicationTrackingRecordModel(Base):
    __tablename__ = "recruitment_application_tracking_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    applicant_profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    career_strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    canonical_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    original_canonical_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    canonical_job_version: Mapped[str] = mapped_column(String(32), default="1", nullable=False)
    employer_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    employer_name: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    job_title: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    role_family: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    portal_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    portal_origin: Mapped[str | None] = mapped_column(String(512), nullable=True)
    job_listing_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    source_platform: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    application_intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    submission_intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    latest_submission_attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    latest_submission_receipt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    employer_application_id: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)
    duplicate_protection_key: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    dossier_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resume_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cover_letter_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    authorization_mode: Mapped[str | None] = mapped_column(String(48), nullable=True)
    authorization_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tracking_origin: Mapped[str] = mapped_column(String(48), default="autonomous_submission", nullable=False)
    operational_state: Mapped[str] = mapped_column(String(64), default="submitted_confirmed", nullable=False, index=True)
    employer_stage: Mapped[str] = mapped_column(String(64), default="not_yet_known", nullable=False, index=True)
    application_outcome: Mapped[str] = mapped_column(String(64), default="undecided", nullable=False, index=True)
    provenance_status: Mapped[str] = mapped_column(String(48), default="source_backed", nullable=False, index=True)
    evidence_quality: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    job_posting_status: Mapped[str] = mapped_column(String(48), default="active", nullable=False, index=True)
    has_status_conflict: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duplicate_superseded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    superseded_by_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    logical_cluster_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    do_not_contact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    first_observed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    latest_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    latest_employer_update_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outcome_decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    projection_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingVersionModel(Base):
    __tablename__ = "tracking_record_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingSubmissionLinkModel(Base):
    __tablename__ = "tracking_submission_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_intent_id: Mapped[str | None] = mapped_column(String(36), unique=True, nullable=True, index=True)
    attempt_id: Mapped[str | None] = mapped_column(String(36), unique=True, nullable=True, index=True)
    receipt_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    application_intent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    attempt_outcome: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_state: Mapped[str] = mapped_column(String(48), default="source_backed", nullable=False)
    is_primary_receipt: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    handoff_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingEventModel(Base):
    __tablename__ = "tracking_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True, index=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    source_kind: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    source_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="source_backed", nullable=False)
    evidence_quality: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    operational_state_after: Mapped[str | None] = mapped_column(String(64), nullable=True)
    employer_stage_after: Mapped[str | None] = mapped_column(String(64), nullable=True)
    outcome_after: Mapped[str | None] = mapped_column(String(64), nullable=True)
    job_posting_status_after: Mapped[str | None] = mapped_column(String(48), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)


class TrackingEventCorrectionModel(Base):
    __tablename__ = "tracking_event_corrections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tracking_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    compensating_event_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    correction_type: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    previous_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    corrected_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingProjectionModel(Base):
    __tablename__ = "tracking_projections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    projection_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    operational_state: Mapped[str] = mapped_column(String(64), nullable=False)
    employer_stage: Mapped[str] = mapped_column(String(64), nullable=False)
    application_outcome: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance_status: Mapped[str] = mapped_column(String(48), nullable=False)
    job_posting_status: Mapped[str] = mapped_column(String(48), nullable=False)
    conflict_details_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    out_of_order_events_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    events_applied_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    corrections_applied_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_event_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    rebuilt_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingStageHistoryModel(Base):
    __tablename__ = "tracking_stage_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dimension: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    from_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    to_value: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance: Mapped[str] = mapped_column(String(48), default="source_backed", nullable=False)
    source_event_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    is_conflict_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    effective_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TrackingStatusObservationModel(Base):
    __tablename__ = "tracking_status_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    adapter_name: Mapped[str] = mapped_column(String(64), nullable=False)
    portal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    portal_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    observation_status: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    observed_raw_label: Mapped[str | None] = mapped_column(String(256), nullable=True)
    mapped_employer_stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mapped_outcome: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="externally_verified", nullable=False)
    evidence_quality: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retry_after_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)


class TrackingSourceHealthModel(Base):
    __tablename__ = "tracking_source_health"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    adapter_name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    portal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    health_status: Mapped[str] = mapped_column(String(32), default="healthy", nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_failure_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_limit_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    checks_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingEmployerResponseModel(Base):
    __tablename__ = "tracking_employer_responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    response_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(48), nullable=False)
    sender_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    sender_role: Mapped[str | None] = mapped_column(String(128), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    raw_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="user_reported", nullable=False)
    evidence_quality: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    responded_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    requires_action: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    action_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingAssessmentModel(Base):
    __tablename__ = "tracking_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    assessment_type: Mapped[str] = mapped_column(String(64), default="coding_challenge", nullable=False)
    platform: Mapped[str | None] = mapped_column(String(128), nullable=True)
    invitation_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    status: Mapped[str] = mapped_column(String(48), default="invited", nullable=False, index=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="user_reported", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingInterviewRoundModel(Base):
    __tablename__ = "tracking_interview_rounds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    round_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    round_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="invited", nullable=False, index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location_or_link: Mapped[str | None] = mapped_column(String(512), nullable=True)
    interviewer_names_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    preparation_package_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="user_reported", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingOfferModel(Base):
    __tablename__ = "tracking_offers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offer_status: Mapped[str] = mapped_column(String(48), default="pending_decision", nullable=False, index=True)
    base_salary: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(16), default="USD", nullable=False)
    pay_period: Mapped[str] = mapped_column(String(32), default="annual", nullable=False)
    bonus_summary: Mapped[str | None] = mapped_column(String(256), nullable=True)
    equity_summary: Mapped[str | None] = mapped_column(String(256), nullable=True)
    benefits_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    work_arrangement: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(256), nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    response_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    hired_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    provenance: Mapped[str] = mapped_column(String(48), default="user_reported", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingWithdrawalModel(Base):
    __tablename__ = "tracking_withdrawals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmation_observed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provenance: Mapped[str] = mapped_column(String(48), default="user_confirmed", nullable=False)
    actor: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    withdrawn_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingImportBatchModel(Base):
    __tablename__ = "tracking_import_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    applicant_profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    source_format: Mapped[str] = mapped_column(String(16), nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="previewed", nullable=False, index=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TrackingImportRowModel(Base):
    __tablename__ = "tracking_import_rows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tracking_import_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    normalized_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    matched_existing_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    errors_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list)


class TrackingDuplicateRelationshipModel(Base):
    __tablename__ = "tracking_duplicate_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    primary_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    duplicate_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(48), nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    detection_reason: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_state: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False, index=True)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingAliasModel(Base):
    __tablename__ = "tracking_aliases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    superseded_record_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    surviving_record_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingNoteModel(Base):
    __tablename__ = "tracking_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note_type: Mapped[str] = mapped_column(String(32), default="general", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str] = mapped_column(String(64), default="user", nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingTagModel(Base):
    __tablename__ = "tracking_tags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    color: Mapped[str] = mapped_column(String(24), default="cyan", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingTagLinkModel(Base):
    __tablename__ = "tracking_tag_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tag_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tracking_tags.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingAttentionItemModel(Base):
    __tablename__ = "tracking_attention_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(16), default="high", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    dedup_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True, index=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingFollowUpRuleModel(Base):
    __tablename__ = "tracking_follow_up_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    trigger_stage: Mapped[str] = mapped_column(String(64), nullable=False)
    wait_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    cooldown_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    max_follow_ups: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    template_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingFollowUpQueueModel(Base):
    __tablename__ = "tracking_follow_up_queue"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    eligibility_state: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    queue_status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_message_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    snoozed_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outbound_sending_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingReminderModel(Base):
    __tablename__ = "tracking_reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recruitment_application_tracking_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reminder_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingNotificationDedupModel(Base):
    __tablename__ = "tracking_notification_dedup"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dedup_key: Mapped[str] = mapped_column(String(192), unique=True, nullable=False, index=True)
    tracking_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    notification_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    channel: Mapped[str] = mapped_column(String(48), default="in_app", nullable=False)
    dispatched_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingDataQualityIssueModel(Base):
    __tablename__ = "tracking_data_quality_issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    issue_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TrackingWorkerCheckpointModel(Base):
    __tablename__ = "tracking_worker_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    worker_name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    last_processed_event_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_processed_cursor: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="idle", nullable=False)
    processed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class TrackingAuditEventModel(Base):
    __tablename__ = "tracking_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tracking_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class TrackingSettingsModel(Base):
    __tablename__ = "tracking_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    portal_monitoring_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    portal_check_interval_minutes: Mapped[int] = mapped_column(Integer, default=360, nullable=False)
    respect_rate_limits: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stale_application_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    default_follow_up_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    small_sample_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    notify_in_app: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_windows_desktop: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    privacy_sanitize_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)












