# Application Answer Preparation & Sensitivity Guards (Stage 31)

## 1. Overview

The `AnswerResolverEngine` resolves screening question answers against verified profile evidence (Stage 21) while preventing unauthorized affirmative declarations for sensitive questions.

## 2. Sensitivity Classification

Questions are classified into distinct sensitivity categories:

| Category | Typical Triggers | Rule |
|---|---|---|
| `work_auth` | "authorized to work", "visa sponsorship" | Requires verified work status from Stage 21 |
| `legal_attestation` | "certify", "penalty of perjury", "true and accurate" | MUST require explicit human confirmation |
| `compensation` | "salary expectation", "minimum base" | Bounded by Stage 25 compensation policy |
| `disability` | "disability status", "accommodation" | Protected demographic self-identification |
| `veteran` | "veteran", "military service" | Protected demographic self-identification |

## 3. Factual Verification vs. Hallucination Defense

- Factual numeric questions (e.g., "years of experience") are computed strictly from verified employment intervals.
- Degree confirmations are derived exclusively from verified education records.
- Missing profile facts are flagged with `AnswerReadinessState.MISSING_FACT` rather than synthesised or guessed.
