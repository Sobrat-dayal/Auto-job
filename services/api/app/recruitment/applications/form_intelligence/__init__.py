"""Stage 32 Application Form Intelligence Engine package."""

from app.recruitment.applications.form_intelligence.capabilities import STAGE32_FORM_CAPABILITIES
from app.recruitment.applications.form_intelligence.service import form_intelligence_service

__all__ = [
    "STAGE32_FORM_CAPABILITIES",
    "form_intelligence_service",
]
