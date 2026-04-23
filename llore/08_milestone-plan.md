# Milestone Plan
## Datasette Sierra Suggest Purchase — Bot-Centric Disambiguation Roadmap

**Document type:** Project plan (epics, milestones, acceptance criteria)  
**Status:** Draft

---

## 1. Workstreams

1) **Bot resolution engine**
   - evidence extraction
   - search planning
   - candidate retrieval + normalization
   - scoring + explainability
   - outcomes + calibration

2) **Workflow and UI**
   - patron submission
   - staff triage + decisioning
   - optional patron confirmation loop

3) **Data and analytics**
   - persistence of bot artifacts
   - dashboards/queries
   - monitoring and QA

4) **Platform hardening**
   - security controls
   - performance limits
   - configuration
   - test reliability and CI

---

## 2. Milestones

### Milestone 1 — Evidence-first foundation
**Objective:** Establish high-signal extraction and stable bot artifacts.

**Epics**
- E1.1 Implement identifier extraction + validation
- E1.2 Implement EvidenceExtractionStage and persist `evidence_packet`
- E1.3 Staff view: “What we extracted” panel

**Deliverables**
- Versioned `evidence_packet_json` stored per suggestion
- Unit test suite for identifier validation
- Minimal analytics query: counts by identifier type present

**Acceptance criteria**
- Given representative inputs, ISBN/ISSN/DOI/URL are detected and validated correctly
- Bot always emits an evidence packet (even if sparse)
- Evidence packet conforms to schema (see schemas doc)

---

### Milestone 2 — Search planning and candidate normalization
**Objective:** Maximize downstream utility by producing robust, tiered query sets and consistent candidates.

**Epics**
- E2.1 Implement SearchPlanStage for catalog keyword search (first target)
- E2.2 Implement candidate schema + normalization mapping
- E2.3 Candidate retrieval adapter for catalog keyword search

**Deliverables**
- `search_plan_json` stored per suggestion
- `candidate_sets_json` stored per suggestion (size-limited, top-N)
- Integration tests with mocked candidate payloads

**Acceptance criteria**
- Search plan includes tiered queries (precision → recall) derived from evidence
- Candidate sets are normalized into a stable schema
- Partial failure still produces artifacts (empty sets with errors recorded)

---

### Milestone 3 — Explainable scoring MVP (“Bayesian-ish”)
**Objective:** Produce defensible confidence scores and a clear decision category.

**Epics**
- E3.1 Feature extraction per candidate (identifier, title/author similarity, edition/year, etc.)
- E3.2 Deterministic scoring model + probability mapping
- E3.3 Decision thresholds and rationale generation

**Deliverables**
- `resolution_report_json` stored per suggestion
- Staff UI: top candidates + confidence + “why” panel

**Acceptance criteria**
- Bot produces a consistent decision category for test fixtures
- Staff can see top feature contributions for the selected candidate
- Conservative defaults: ambiguous requests fall into staff review / confirmation

---

### Milestone 4 — Feedback loops and analytics dashboards
**Objective:** Close the loop: capture outcomes, enable calibration, and provide operational visibility.

**Epics**
- E4.1 Staff outcome labeling: accept bot pick / select another / request more info / reject
- E4.2 Optional patron confirmation UX for ambiguous cases (top-3 selection or “none of these”)
- E4.3 Analytics views and dashboards in Datasette

**Deliverables**
- Outcome labels persisted as part of suggestion workflow
- Dashboard queries:
  - resolution rate by input type
  - override rate by confidence bucket
  - ambiguity drivers
  - source effectiveness
  - throughput / latency
  - top query tiers used (precision vs recall)

**Acceptance criteria**
- Outcome labels enable “override rate vs confidence” analysis
- Staff can identify top ambiguity drivers from stored artifacts
- Regression fixture set expanded using real-ish anonymized examples

---

### Milestone 5 — Production hardening and extensibility
**Objective:** Operational readiness and expansion to additional sources.

**Epics**
- E5.1 Config-driven enablement of sources (catalog vs consortium vs authority)
- E5.2 Performance: caching, timeouts, rate limits, top-N trimming, JSON size policies
- E5.3 Security review: roles, CSRF, PII considerations, retention
- E5.4 CI/CD hardening: determinism, lockfile policy, stable integration tests

**Deliverables**
- Documented configuration patterns in `datasette.yaml`
- Source adapter interface spec + additional adapters as approved
- Operational playbook (runbook)

**Acceptance criteria**
- Predictable runtime behavior under expected concurrency
- Clear knobs for limiting cost/latency and payload size
- Security posture validated for staff-only access

---

## 3. Project management artifacts (recommended)

- **Backlog structure**
  - Epics aligned to milestones (E1.x, E2.x, etc.)
  - Stories broken down by stage + UI integration
  - Definition of Done (DoD): tests + schema conformance + docs

- **RACI (lightweight)**
  - Engineering: implementation, tests, schema contracts
  - ILS stakeholders: source selection, policy constraints, staff workflow validation
  - Product owner: acceptance criteria, milestone prioritization

- **Cadence**
  - Weekly review: metrics from dashboards + bug triage
  - Iteration focus: top ambiguity drivers and highest override-confidence mismatches
