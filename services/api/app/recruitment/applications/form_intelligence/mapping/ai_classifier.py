"""Optional AI-assisted Form Classification & Validation Gate (Stage 32 + Stage 11)."""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.ai.contracts import ChatMessage, InferenceRequest, TaskCategory
from app.ai.factory import get_ai_gateway
from app.recruitment.applications.form_intelligence.contracts import (
    AIFormFieldClassificationContract,
)
from app.recruitment.applications.form_intelligence.errors import AIOutputValidationError
from app.recruitment.applications.form_intelligence.security.prompt_injection import (
    prompt_injection_defense,
)
from app.recruitment.applications.form_intelligence.security.redaction import data_redactor

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.mapping.ai")


class AIFormUnderstandingValidator:
    """Calls Stage 11 AI Gateway with strict minimal redacted metadata and validates typed outputs."""

    async def classify_ambiguous_field(
        self,
        field_id: str,
        raw_label: str,
        control_type: str,
        tag: str,
        use_ai: bool = False,
    ) -> Optional[AIFormFieldClassificationContract]:
        """Requests structured semantic classification without ever sending applicant PII/dossiers."""
        if not use_ai or not raw_label:
            return None

        # Check prompt injection before passing untrusted label to LLM!
        scan = prompt_injection_defense.scan_text(raw_label)
        safe_label = data_redactor.redact_text(scan.sanitized_text)

        prompt = (
            "Classify the semantic meaning of this single web form field using ONLY the label and control type.\n"
            f"Field ID: {field_id}\n"
            f"Tag: {tag}\n"
            f"Control Type: {control_type}\n"
            f"Label Text: {safe_label[:200]}\n"
            "Respond strictly in JSON matching fields: field_id, proposed_semantic_category, "
            "source_evidence, suggested_mapping_key, uncertainty, sensitivity_category, review_required."
        )

        try:
            gateway = get_ai_gateway()
            req = InferenceRequest(
                task_category=TaskCategory.STRUCTURED_EXTRACTION,
                messages=[ChatMessage(role="user", content=prompt)],
                response_format="json_object",
            )
            resp = await gateway.generate(req)
            raw_json = resp.structured_data or (json.loads(resp.content) if resp.content else {})
            return self.validate_ai_output(
                raw_json=raw_json,
                expected_field_id=field_id,
                valid_applicant_keys={
                    "first_name",
                    "last_name",
                    "full_name",
                    "email",
                    "phone",
                    "city",
                    "country",
                    "linkedin_url",
                    "github_url",
                    "education",
                    "employment_history",
                    "skills",
                    "work_authorization",
                    "sponsorship",
                },
            )
        except AIOutputValidationError:
            raise
        except Exception as exc:
            logger.info(f"Optional AI field classification bypassed cleanly: {exc}")
            return None

    def validate_ai_output(
        self,
        raw_json: dict[str, Any],
        expected_field_id: str,
        valid_applicant_keys: set[str],
    ) -> AIFormFieldClassificationContract:
        """Strictly validates model output against schema, field identity, and hallucinated facts."""
        if not isinstance(raw_json, dict):
            raise AIOutputValidationError("AI classification response is not a JSON object.")

        if raw_json.get("field_id") != expected_field_id:
            raise AIOutputValidationError(
                f"AI response field_id '{raw_json.get('field_id')}' mismatch; expected '{expected_field_id}'."
            )

        # Reject prompt injection directives inside AI text fields
        evidence = str(raw_json.get("source_evidence", ""))
        if prompt_injection_defense.scan_text(evidence).detected:
            raise AIOutputValidationError("AI response source_evidence contained unsafe directive strings.")

        suggested_key = raw_json.get("suggested_mapping_key")
        if suggested_key and str(suggested_key) not in valid_applicant_keys:
            raise AIOutputValidationError(
                f"AI suggested unauthorized or nonexistent applicant mapping key '{suggested_key}'."
            )

        return AIFormFieldClassificationContract(**raw_json)


ai_form_validator = AIFormUnderstandingValidator()
