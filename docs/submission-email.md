# Submission Email

**Subject:** MLOps Technical Assignment Submission – G12

Hi Team,

Please find my G12 MLOps Platform technical assignment submission below.

**Role level:** G12 – Principal Software Engineer / Technical Lead

**GitHub repository:** `<insert repository URL>`

**Architecture summary:**  
The solution is a modular MLOps control plane built with Angular, FastAPI and PostgreSQL. The API and deployment worker are separate processes. Deployment intent, idempotency, audit event and durable job are persisted atomically. Workers use stable external operation IDs, failure classification, attempt history and reconciliation to handle partial failure safely. Production approval, environment-level concurrency and known-good rollback are backend-enforced.

**Run command:**

```text
docker compose up --build
```

**Test command:**

```text
cd backend && pytest --cov=app --cov-report=term-missing
```

**Demo:**  
Open `http://localhost:4200`. API documentation is available at `http://localhost:8000/docs`. The recommended demo flow is documented in `docs/interview-defense.md`.

**Known limitations:**  
The external serving runtime and enterprise OIDC are represented through explicit interfaces/design boundaries. PostgreSQL holds the small supplied metric dataset for the demo; production telemetry evolution is documented separately. Supplied seed-file inconsistencies are preserved and explicitly reconciled by the importer.

**Estimated effort:**  
`<insert honest elapsed effort>`

Regards,  
`<Candidate Name>`
