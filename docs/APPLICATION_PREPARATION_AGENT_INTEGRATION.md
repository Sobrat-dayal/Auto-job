# Application Preparation Multi-Agent Integration (Stage 31)

## 1. Specialist Agent Collaboration

Stage 31 coordinates specialist agents to prepare comprehensive job dossiers without human micro-management:

```mermaid
flowchart TD
    Sup[Recruitment Supervisor] --> AppAgent[Application Specialist Agent]
    AppAgent --> ProfAgent[Applicant Profile Agent: Stage 21]
    AppAgent --> ResAgent[Resume Intelligence Agent: Stage 23]
    AppAgent --> WriteAgent[Recruitment Writing Agent: Stage 24]
    AppAgent --> VerifAgent[Verification Agent]
    VerifAgent --> SafetyCheck[Validate Factual Integrity & Hashes]
```

## 2. Agent Tool Registration (`application.*`)

18 discrete capabilities registered in the specialist agent framework:
- `application.intent.create`
- `application.intent.inspect`
- `application.intent.validate`
- `application.intent.cancel`
- `application.dossier.prepare`
- `application.dossier.inspect`
- `application.documents.resolve`
- `application.answers.resolve`
- `application.readiness.evaluate`
- `application.plan.create`
- `application.plan.validate`
- `application.plan.inspect`
- `application.plan.execute_local`
- `application.plan.get_status`
- `application.approvals.list`
- `application.reviews.inspect`
- `application.preparation.get_history`
- `application.preparation.get_diagnostics`
