"""Screening question semantics & qualifier analyzer (Stage 32)."""

from __future__ import annotations

import re
from typing import Any, Optional

from app.recruitment.applications.form_intelligence.contracts import (
    ControlType,
    ScreeningQuestionCategory,
    SemanticCategory,
)


class QuestionSemanticsAnalyzer:
    """Analyzes screening questions, preserving units, logical qualifiers, and professional vs academic context."""

    QUALIFIERS: list[tuple[str, re.Pattern[str]]] = [
        ("at_least", re.compile(r"\bat\s+least\b|\bminimum\b|\bor\s+more\b", re.I)),
        ("up_to", re.compile(r"\bup\s+to\b|\bmaximum\b|\bless\s+than\b", re.I)),
        ("currently", re.compile(r"\bcurrently\b|\bpresently\b", re.I)),
        ("previously", re.compile(r"\bpreviously\b|\bformer\b|\bpast\b", re.I)),
        ("paid_professional", re.compile(r"\bpaid\b|\bprofessional(?:ly)?\b|\bindustry\b|\bcommercial\b|\bfull[\s-]*time\s+work\b", re.I)),
        ("academic", re.compile(r"\bacademic(?:ally)?\b|\buniversity\b|\bschool\b|\bcoursework\b", re.I)),
        ("full_time", re.compile(r"\bfull[\s-]*time\b", re.I)),
        ("part_time", re.compile(r"\bpart[\s-]*time\b", re.I)),
        ("within_past_year", re.compile(r"\bwithin\s+the\s+past\s+year\b|\blast\s+12\s+months\b", re.I)),
        ("jurisdiction_specific", re.compile(r"\bin\s+(?:the\s+)?(?:united\s+states|u\.?s\.?|canada|uk|eu|this\s+country|this\s+jurisdiction)\b", re.I)),
    ]

    DURATION_RE = re.compile(r"\bhow\s+many\s+(years?|months?)\b|\b(years?|months?)\s+of\b", re.I)

    def analyze_question(
        self,
        question_text: str,
        control_type: ControlType,
        semantic_category: SemanticCategory,
    ) -> dict[str, Any]:
        text = (question_text or "").strip()
        qualifiers = [q_name for q_name, pat in self.QUALIFIERS if pat.search(text)]

        unit: Optional[str] = None
        is_duration = False
        m = self.DURATION_RE.search(text)
        if m:
            is_duration = True
            raw_unit = (m.group(1) or m.group(2) or "years").lower()
            unit = "months" if raw_unit.startswith("month") else "years"

        is_boolean = control_type in (ControlType.RADIO_GROUP, ControlType.CHECKBOX) or text.lower().startswith(
            ("do you ", "have you ", "are you ", "will you ", "can you ")
        )

        # Experience context separation (prevent confusing academic projects with paid professional work!)
        exp_context: Optional[str] = None
        if "paid_professional" in qualifiers:
            exp_context = "paid_professional"
        elif "academic" in qualifiers:
            exp_context = "academic"

        # Detailed question category
        q_cat = ScreeningQuestionCategory.OTHER
        lower = text.lower()
        if is_duration or semantic_category == SemanticCategory.SKILLS:
            if any(k in lower for k in ("python", "rust", "java", "c++", "typescript", "javascript", "sql", "go")):
                q_cat = (
                    ScreeningQuestionCategory.YEARS_OF_EXPERIENCE
                    if is_duration
                    else ScreeningQuestionCategory.PROGRAMMING_LANGUAGES
                )
            elif any(k in lower for k in ("react", "fastapi", "django", "kubernetes", "docker")):
                q_cat = ScreeningQuestionCategory.FRAMEWORK_EXPERIENCE
            elif is_duration:
                q_cat = ScreeningQuestionCategory.YEARS_OF_EXPERIENCE
            else:
                q_cat = ScreeningQuestionCategory.TECHNICAL_EXPERIENCE
        elif semantic_category == SemanticCategory.SPONSORSHIP:
            q_cat = ScreeningQuestionCategory.SPONSORSHIP
        elif semantic_category == SemanticCategory.WORK_AUTHORIZATION:
            q_cat = ScreeningQuestionCategory.WORK_AUTHORIZATION
        elif semantic_category == SemanticCategory.EDUCATION:
            q_cat = (
                ScreeningQuestionCategory.GRADUATION_DATE
                if "graduat" in lower
                else ScreeningQuestionCategory.EDUCATION
            )
        elif semantic_category == SemanticCategory.EMPLOYMENT_HISTORY:
            q_cat = ScreeningQuestionCategory.EMPLOYMENT_HISTORY
        elif semantic_category == SemanticCategory.AVAILABILITY:
            q_cat = ScreeningQuestionCategory.AVAILABILITY
        elif semantic_category == SemanticCategory.COMPENSATION:
            q_cat = ScreeningQuestionCategory.COMPENSATION_EXPECTATIONS
        elif semantic_category == SemanticCategory.RELOCATION:
            q_cat = ScreeningQuestionCategory.RELOCATION
        elif "travel" in lower:
            q_cat = ScreeningQuestionCategory.TRAVEL
        elif "why" in lower or "describe" in lower or control_type == ControlType.TEXTAREA:
            q_cat = ScreeningQuestionCategory.PROFESSIONAL_NARRATIVE

        # A reusable boolean skill answer ("Have you used Python?") MUST NOT satisfy duration questions!
        reusable_match_eligible = not (is_duration and is_boolean)

        return {
            "question_category": q_cat,
            "unit": unit,
            "qualifiers": qualifiers,
            "experience_context": exp_context,
            "is_boolean_question": is_boolean and not is_duration,
            "is_duration_question": is_duration,
            "reusable_match_eligible": reusable_match_eligible,
        }


question_semantics_analyzer = QuestionSemanticsAnalyzer()
