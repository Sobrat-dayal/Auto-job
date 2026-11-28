"""Capability registry defining local preparation vs future stage execution boundaries."""

from __future__ import annotations

from typing import Any
from app.recruitment.applications.preparation.contracts import (
    SideEffectClass,
    StepCapabilityAvailability,
)


class PreparationCapabilitiesRegistry:
    """Declares capabilities and explicitly blocks future external execution capabilities."""

    CAPABILITIES: dict[str, dict[str, Any]] = {
        # Local Implemented Capabilities (Stage 31)
        "application.intake.validate": {
            "title": "Validate Applicant & Job Records",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.READ_ONLY,
            "description": "Deterministic validation of applicant snapshot and canonical job.",
        },
        "application.policy.verify": {
            "title": "Verify Career Policies",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.READ_ONLY,
            "description": "Enforce Stage 25 employer blocklists and arrangement constraints.",
        },
        "application.documents.resolve": {
            "title": "Select Approved Documents",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.LOCAL_ARTIFACT_WRITE,
            "description": "Select approved resumes, cover letters, and portfolio references.",
        },
        "application.answers.resolve": {
            "title": "Resolve Screening Answers",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.LOCAL_COMPUTATION,
            "description": "Map known screening questions to approved Answer Library facts.",
        },
        "application.dossier.prepare": {
            "title": "Assemble Application Dossier",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.LOCAL_STATE_MUTATION,
            "description": "Assemble and version local preparation package.",
        },
        "application.readiness.evaluate": {
            "title": "Evaluate Application Readiness",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.LOCAL_COMPUTATION,
            "description": "Compute multi-category readiness report.",
        },
        "application.approvals.check": {
            "title": "Evaluate Approval Gates",
            "availability": StepCapabilityAvailability.IMPLEMENTED,
            "side_effect_class": SideEffectClass.LOCAL_COMPUTATION,
            "description": "Check standing grants and route sensitive decisions to user.",
        },

        # Future Stage Execution Capabilities (Stages 32-35) - UNAVAILABLE IN STAGE 31
        "stage32_form_understanding": {
            "title": "Live Application Form Understanding",
            "availability": StepCapabilityAvailability.FUTURE_STAGE,
            "side_effect_class": SideEffectClass.EXTERNAL_READ,
            "description": "Reserved for Stage 32: live ATS form inspection and schema recognition.",
        },
        "stage33_form_completion": {
            "title": "Authorized Form Completion",
            "availability": StepCapabilityAvailability.FUTURE_STAGE,
            "side_effect_class": SideEffectClass.EXTERNAL_DRAFT_MUTATION,
            "description": "Reserved for Stage 33: authorized browser field population.",
        },
        "stage34_application_submission": {
            "title": "Authorized Application Submission",
            "availability": StepCapabilityAvailability.FUTURE_STAGE,
            "side_effect_class": SideEffectClass.EXTERNAL_SUBMISSION,
            "description": "Reserved for Stage 34: verified external employer submission.",
        },
        "stage35_application_tracking": {
            "title": "Application Outcome Tracking",
            "availability": StepCapabilityAvailability.FUTURE_STAGE,
            "side_effect_class": SideEffectClass.READ_ONLY,
            "description": "Reserved for Stage 35: application lifecycle monitoring.",
        },
    }

    @classmethod
    def get_capability(cls, capability_id: str) -> dict[str, Any] | None:
        return cls.CAPABILITIES.get(capability_id)

    @classmethod
    def is_available(cls, capability_id: str) -> bool:
        cap = cls.get_capability(capability_id)
        if not cap:
            return False
        return cap["availability"] == StepCapabilityAvailability.IMPLEMENTED


preparation_capabilities_registry = PreparationCapabilitiesRegistry()
