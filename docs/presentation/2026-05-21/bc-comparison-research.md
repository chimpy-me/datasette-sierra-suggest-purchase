# BiblioCommons Suggest-a-Purchase — Comparison Notes

> Research deliverable for slides 2-3 and Q&A appendix slide 10 of the 2026-05-21 leadership presentation. Compiled from a general-purpose subagent's findings (transcript-only; subagent's direct Write to this path was sandbox-blocked, so this file is reconstructed from its inline summary). Evidence base: WebSearch result summaries across ~11 queries (the subagent's WebFetch was denied in its session). Sources are public product pages, Marshall Breeding's *Library Technology Guides* writeups, and BiblioCommons knowledge-base entries.

## What BC does well (slide 2 material)

- **Embedded in the patron's existing BiblioCommons experience.** BiblioSuggest is part of BiblioCore — patrons don't learn a new tool; they suggest from the same UI they search and manage holds in.
- **"View My Suggestions" patron tracking.** Patrons can see the status of their previous suggestions.
- **Configurable monthly cap per patron.** Keeps the queue manageable and predictable.
- **Auto-approve list for renowned authors.** Reduces selector workload on obvious-buy items.
- **Catalog-search dedup against the BC harvested index.** Suggestions are checked against what BC already knows about CHPL's catalog before they reach the staff queue.
- **Closed-building lockout setting (2024/2025).** Optional flag to disable suggestions during closure events.
- **Downloadable staff reports.** Standard reporting outputs for selectors.

## Where BC's one-size-fits-many model cannot reach (slide 3 material)

These are gaps where no public evidence was found that BC offers the capability. Marked as inferred-absence, not asserted-absence — the right framing in the room is *"not part of what BiblioSuggest exposes to libraries."*

- **Deep Sierra integration beyond bib/item/circ sync.** Marshall Breeding documents BC's Sierra connector as syncing bib/item/authority + circulation + patron auth in near-real-time, but **no public evidence** of acquisitions write-back, ordering integration, or order-status visibility from BiblioSuggest.
- **Outward API for BiblioSuggest data.** **No public evidence** of an external API that other systems (custom dashboards, audit tools, BI) can read suggestion records from.
- **Per-action audit log.** **No public evidence** of a granular event trail on each suggestion (who viewed it, every status transition, every staff comment).
- **Work-cluster dedup.** BC's catalog-dedup is against bib records, not work-clusters; multiple editions of the same work are not collapsed during dedup checks.
- **Patron-side enrichment.** **No public evidence** of automatic enrichment using Open Library, Wikidata, DOI extraction, or URL-paste resolution (Amazon links → ISBN, etc.).
- **CHPL-specific business logic.** Customization knobs publicly exposed are: monthly cap, auto-approve list, closure lockout, form field dropdowns. CHPL-specific selection criteria or workflow rules are not a documented capability.

## Detailed comparison table (appendix slide 10)

| Capability | BiblioCommons BiblioSuggest | Our build (Suggest-a-Purchase + suggest-a-bot) |
|---|---|---|
| Patron auth | Sierra patron auth via BC connector | Sierra patron auth direct, card + PIN |
| Patron submission form | Embedded in BC UI | Standalone Datasette page, our look |
| "My Requests" tracker | Yes ("View My Suggestions") | Yes (`/suggest-purchase/my-requests`) |
| Monthly cap per patron | Yes (configurable) | Not yet (could be added) |
| Auto-approve list | Yes (renowned authors) | Not yet (M5 staff assist) |
| Catalog dedup | Against BC's harvested bib index | Against Sierra directly via SierraClient catalog methods |
| Work-cluster dedup | No (bib-level) | Not yet, but data model supports it (CandidateSets) |
| Open Library enrichment | No public evidence | **Yes** (M3 — auto-fetches authoritative metadata when not in catalog) |
| ISBN extraction | No public evidence | **Yes** (M1 — from free-text and pasted URLs) |
| DOI extraction | No public evidence | **Yes** (M1 — scholarly material) |
| URL-paste resolution (Amazon → ISBN) | No public evidence | **Yes** (M1) |
| Audit trail | Standard BC reports | **Yes — `request_events` table; every status change, bot run, login recorded** |
| Staff review surface | BC staff UI | Datasette table view (familiar to CHPL data culture) |
| CSV export | Standard BC reports | Datasette `.csv` with CSV-safety sanitization |
| External API | No public evidence | Datasette JSON API (every table queryable) |
| LLM-based input refinement | No | M4 — coming |
| Custom selection guidance | No | M5 — design exists |
| Closed-building lockout | Yes (2024/2025) | Not yet |
| Pricing | Bundled in BiblioCore (per-capita, 2015 archived quote shows floor pricing) | Runs on existing CHPL infrastructure; no ongoing software cost |

## Sources consulted

- BiblioCommons product pages and knowledge base
- Marshall Breeding's *Library Technology Guides* (public profiles and writeups on BC's Sierra connector architecture)
- Public library blog posts / case studies on BC implementations
- BC release notes / changelogs for 2024 and 2025 closed-building lockout feature

Specific URLs are recorded in the subagent's transcript at task ID `ae52c4416048396a9` (not in this file because the subagent could not Write here directly — see header note).

## Confidence + gaps

- **Well-grounded:** BC feature list (BiblioSuggest UX, monthly caps, auto-approve, catalog dedup, staff reports). Multiple independent sources corroborate.
- **Inferred-absence (not asserted-absence):** All "no public evidence found" bullets. The right framing in the room is *"not part of what BiblioSuggest exposes to libraries"* — never assert outright that BC cannot do something.
- **Unknown:** Current BC pricing (only a 2015 archived quote was found). BiblioSuggest's per-feature pricing (it appears bundled, not separately priced).
- **Methodology limit:** The subagent's WebFetch was sandbox-denied in its session; all evidence came from WebSearch result summaries. A follow-up with direct WebFetch access could fill gaps and confirm specific quotes — worth doing if leadership pushes back on any specific claim.

## Talk-time framing notes

1. Lead with what BC does well (slide 2). Do not skip this — it earns the credibility to talk about gaps without sounding like a vendor knock.
2. Use the phrase **"not part of what BiblioSuggest exposes to libraries"** rather than "BC can't do that." The first is defensible from the evidence; the second is not.
3. If asked "could BC add these features for us?" — the honest answer is *"They would need to add them for everyone. Per-library customization is not their model. And the toolchain — not this one app — is what really matters here."*
