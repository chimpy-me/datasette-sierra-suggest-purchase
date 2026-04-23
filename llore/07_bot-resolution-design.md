# Bot Resolution Design
## Datasette Sierra Suggest Purchase — Bot-Centric Disambiguation and Evidence Pipeline

**Document type:** Architecture + Technical Design  
**Status:** Draft (implementation-guiding)  
**Primary goal:** Convert patron-provided “omni input” + narrative context into a structured evidence packet, a robust search plan, normalized candidate sets, and an auditable resolution score.

---

## 1. Executive summary

The Suggest Purchase Bot is a **bibliographic disambiguation and enrichment pipeline**. It accepts:

- **Omni input (required):** title/author/ISBN/ISSN/DOI/URL—anything the patron has.
- **Narrative context (optional):** edition/format/series/language cues and other descriptive hints.

The bot produces:

1) a **versioned evidence packet** (structured extraction results),  
2) a **search plan** (tiered queries per search target),  
3) **candidate sets** (normalized result candidates per source), and  
4) a **resolution report** (probability, decision category, and feature-based rationale).

All artifacts are persisted for:

- staff explainability and trust,
- auditing and debugging,
- and analytics / visualization (resolution rate, ambiguity drivers, calibration).

---

## 2. Architectural principles

### 2.1 Bot-first processing
- No meaningful client-side parsing or detection.
- All extraction, normalization, query generation, scoring, and explainability occur server-side in the bot.

### 2.2 Evidence is not truth
Patron text is treated as **evidence** and may be incomplete or wrong. The system must:
- validate identifiers (e.g., check digits),
- generate multiple queries for recall,
- score candidates using multiple independent signals,
- and remain conservative about auto-resolution.

### 2.3 Explainability by default
Every resolved recommendation must include:
- a candidate list,
- feature values and contributions,
- and a human-readable summary of “why this is likely the intended item.”

### 2.4 Contracts first
The bot artifacts are **stable, versioned JSON contracts**. They are the backbone of:
- unit tests,
- integration tests,
- dashboards,
- and future model calibration.

---

## 3. Inputs

### 3.1 Required: omni input
A single line of free text that may contain:
- ISBN-10/ISBN-13
- ISSN
- DOI
- URLs (publisher/retailer/discovery pages)
- title/author text
- “anything else” (series, nickname, etc.)

### 3.2 Optional: narrative context
A textarea used to capture:
- edition cues (“2nd edition”, “revised”, “unabridged”)
- format preference cues (“audiobook”, “ebook”)
- series/volume hints (“book 3”, “vol. 2”)
- language / translator cues
- disambiguating notes (“not the movie”, “the 2021 version”, etc.)

### 3.3 Optional: explicit structured preferences (if present in UI)
If the UI includes any structured fields (format, language), they should be passed to the bot as **typed hints** and treated as strong evidence (but still evidence).

---

## 4. Pipeline overview

The bot is implemented as a staged pipeline. Each stage:
- consumes a **context object**,
- produces a stage result,
- and appends/persists artifacts.

### Recommended stage sequence

1) **EvidenceExtractionStage**  
   Extract and validate identifiers; normalize text; parse narrative hints; optionally use a local LLM for *extraction only*.

2) **SearchPlanStage**  
   Generate tiered query variants per target (catalog keyword search, consortium/discovery, optional authority sources).

3) **CandidateRetrievalStage**  
   Execute searches; normalize results into a single candidate schema; apply per-source limits.

4) **ResolutionScoringStage**  
   Compute feature vectors per candidate; score; map to probability; apply thresholds; emit resolution decision and rationale.

5) **OutcomeCapture (staff/patron feedback loop)**  
   Persist overrides/confirmations as labels for calibration and QA reporting.

---

## 5. Evidence extraction (Stage 1)

### 5.1 Deterministic extraction and validation

**Identifier detection** uses regex + validators to prevent false positives from polluting scoring:

- ISBN-10 / ISBN-13: regex + check digit validation
- ISSN: regex + checksum validation
- DOI: regex (optionally verify via a resolver later)
- URL: parse and classify domain; attempt embedded identifier extraction
- Wikidata QID (optional): detect `Q[1-9][0-9]*` and treat as a high-leverage pivot

**Normalization**:
- trim and collapse whitespace,
- normalize punctuation,
- lowercase for matching but preserve original text,
- canonicalize ISBN (strip hyphens/spaces),
- URL normalization (strip common tracking parameters, normalize scheme/host if desired).

### 5.2 Narrative hint extraction

The narrative textarea is processed to extract hints such as:
- edition and version language,
- year references,
- format preference cues (even if no structured UI field exists),
- series name / volume indicators,
- language/translator signals.

**Optional local LLM usage**:
- Allowed: extraction into structured fields and query expansion.
- Not allowed: direct “final decision” authority.

### 5.3 Evidence packet

The stage outputs a versioned JSON artifact:
- `evidence_packet` (see `09_bot-artifacts-json-schemas.md`).

---

## 6. Search plan generation (Stage 2)

The bot produces a per-target plan of queries in tiers (precision → recall):

- **Tier 1 (exact):** identifier queries (ISBN/ISSN/DOI), URL-derived IDs
- **Tier 2 (high precision):** “title + author” variants, quoted phrases
- **Tier 3 (recall):** keyword expansions, fuzzy tokens, series/volume variants
- **Tier 4 (fallback):** best-effort queries when extraction is weak

Each query in the plan includes:
- `query_string`
- `tier`
- `rationale`
- `expected_precision` (qualitative)
- `source_target` (catalog / consortium / authority)

Output artifact:
- `search_plan` (see schemas doc)

---

## 7. Candidate retrieval and normalization (Stage 3)

### 7.1 Per-source adapters
Each search target is represented by an adapter that:
- accepts a query string and optional filters,
- returns raw result payloads,
- maps results into a normalized candidate model.

### 7.2 Normalized candidate model (core fields)
Candidates should include (where available):
- identifiers: ISBNs, ISSN, DOI
- title, subtitle
- authors/creators
- publisher, publication year
- format/media type
- language
- series + volume indicators
- source metadata: source name, ranking position, raw score if supplied

Output artifact:
- `candidate_sets` (per source, per query) with normalized candidates

---

## 8. Resolution scoring (Stage 4)

### 8.1 Feature extraction per candidate
Compute a feature vector describing match strength between evidence and candidate:

- `isbn_exact_match` / `isbn_partial_match`
- `issn_exact_match`
- `doi_exact_match`
- `title_similarity`
- `author_similarity`
- `year_proximity`
- `edition_hint_match`
- `format_alignment`
- `language_alignment`
- `url_consistency`
- `source_reliability_weight` (catalog vs other)

### 8.2 Scoring model
MVP scoring should be deterministic and inspectable:

- weighted sum / log-odds style scoring
- score → probability mapping
- conservative thresholds

Recommended decision categories:
- `auto_resolved` (high probability and strong margin)
- `needs_patron_confirmation` (reasonable but ambiguous)
- `needs_staff_review` (low evidence or conflicting candidates)

Output artifact:
- `resolution_report` (top N candidates, probabilities, feature contributions, decision)

---

## 9. Persistence and analytics

Persist artifacts per suggestion:
- evidence packet
- search plan
- candidate sets (top N only; normalized; size-limited)
- resolution report
- stage timestamps and durations
- outcome labels (staff accept/override, patron confirm/deny)

Analytics use cases:
- resolution rate by input type (identifier vs free text vs URL)
- ambiguity drivers (missing author, series-only, edition mismatch, etc.)
- override rates and confidence calibration
- per-source effectiveness (catalog vs consortium vs authority)
- throughput / latency
- staff workload proxies (touch count, back-and-forth frequency)

---

## 10. Operational considerations

- Timeouts and retries for external sources
- Per-source rate limits
- Caching for common resolutions (optional; later milestone)
- Data retention for candidate payloads (size + policy)
- Security: staff-only visibility; redact/handle PII in narrative
- Deterministic behavior under partial failure (still produce artifacts)

---

## 11. Implementation checklist (technical)

- [ ] Define stable JSON contracts (schemas) for artifacts
- [ ] Implement identifier regex + validators (ISBN/ISSN/DOI/URL/QID)
- [ ] Implement EvidenceExtractionStage
- [ ] Implement SearchPlanStage for catalog keyword search
- [ ] Implement candidate normalization model + adapters
- [ ] Implement feature extraction + scoring + thresholding
- [ ] Persist all artifacts and timestamps per run
- [ ] Capture staff outcomes as labels
- [ ] Build baseline Datasette queries/pages for analytics
