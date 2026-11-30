# Application Form Question Semantics & Ambiguity Prevention

## 1. Semantic Analyzer (`QuestionSemanticAnalyzer`)

Implemented in [semantics.py](file:///e:/proooo/AUTO%20JOB/services/api/app/recruitment/applications/form_intelligence/questions/semantics.py) and persisted in `ApplicationFormQuestionClassificationModel`. Analyses nuanced screening questions beyond keyword matching to prevent silent misrepresentation.

## 2. Critical Semantic Distinctions

1. **Paid Professional vs. Academic / Personal Experience**:
   - `_PAID_PROF_RE` detects phrases like *"paid professional"*, *"industry experience"*, *"commercial employment"*.
   - Sets `requires_paid_employment = True`, preventing academic coursework or personal/GitHub projects from satisfying paid experience questions (`test_wrong_experience_mapping_academic_vs_paid_professional`).
2. **Work Authorization vs. Visa Sponsorship Distinction**:
   - Explicitly separates current legal right to work (`SemanticCategory.WORK_AUTHORIZATION`) from future immigration sponsorship requirements (`SemanticCategory.SPONSORSHIP`).
3. **Relocation vs. Remote / Geographic Eligibility**:
   - Flags `SemanticCategory.RELOCATION` and captures country/state/city granularity so Stage 32 respects city-only data minimization without leaking full street addresses.
4. **Education Completion Status (`completed` vs. `expected` Graduation)**:
   - Distinguishes completed degree graduation dates from anticipated graduation dates and detects multi-degree conflicts for human clarification.
5. **Custom Free-Text Screening Questions**:
   - Detects word/character length budgets, prompt topics, and attaches ambiguity flags (`is_ambiguous = True`, `ambiguity_reason`) whenever factual grounding requires manual review.
