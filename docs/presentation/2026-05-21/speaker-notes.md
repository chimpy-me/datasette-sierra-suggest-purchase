# Speaker Notes — CHPL Leadership Presentation 2026-05-21

> 15 minutes. Senior leadership / department heads. Tone: confident, plainspoken, respectful of BiblioCommons. The funding ask is a soft, deferred note — not the spine.

---

## Slide 1 — Title + thesis (30s)

- Open with the title line: *"Suggest-a-Purchase — built with agentic coding assistance."*
- Speak the thesis directly: *"Agentic coding assistance has given CHPL a new capability. Suggest-a-Purchase is the proof."*
- Brief acknowledgment: *"Some of you saw an earlier version of this at the April 24 stakeholder demo with the Materials Selection & Acquisition Manager."*
- Frame what's coming: *"Today I want to walk through what it does, how it got built, and what becomes possible next."*

---

## Slide 2 — The landscape today (~1 min)

- *"CHPL already has a way for patrons to suggest purchases — BiblioCommons handles this through BiblioSuggest, embedded in BiblioCore."*
- *"It works. Patrons see a familiar form, they can track 'My Suggestions', monthly caps keep the queue manageable, and staff get a downloadable report."*
- *"This is part of our BiblioCore investment — we are not stepping away from that."*
- (Brief pause — set the stage before introducing what's different.)

---

## Slide 3 — Where vendor solutions cannot reach (~1 min)

- *"BiblioCommons builds one product for hundreds of libraries. That's the SaaS bargain — and for many things it works fine."*
- *"But it does leave CHPL-specific gaps. Deep Sierra integration beyond what comes out of the box. Workflows that fit OUR selection model. Automatic enrichment from authoritative sources like Open Library. A granular audit trail our accountability story increasingly needs."*
- *"Those gaps are the kind of thing no vendor can profitably customize per-library. They're also exactly the kind of thing a capable internal toolchain can close."*

---

## Slide 4 — What we built (~1 min)

- *"Suggest-a-Purchase is a small application that sits alongside BiblioCommons — it doesn't replace it."*
- *"Architecture in one sentence: a patron logs in with their library card, submits a request, an automated 'suggest-a-bot' enriches that request from Sierra and Open Library, and staff review through a Datasette table view they're already familiar with."*
- *"It's built on tools CHPL already owns: Sierra, our existing servers, public APIs."*
- Transition: *"Easier to show you than to describe — let me bring it up."*

---

## Slide 5 — DEMO (4–5 min)

> **(Not narration — this is the live demo. See `DEMO.md` § Walkthrough Script. The 2-minute embedded recording is the safety net if the live URL fails.)**

Beats (per Section 4 of the design spec):
- A — Patron login + submit live (45s)
- B — My Requests with seeded rows (30s)
- C — Staff Datasette view, 3 seeded requests: Yellowface, TheWomen, Amazon URL (2 min)
- D — Status update + audit row (45s)

If you start running long: drop beat D first, then truncate beat C narration.

---

## Slide 6 — How it got built (~1 min)

- *"I built this myself, with an agentic coding assistant — Anthropic Claude — as a pair."*
- *"335 automated tests. Design-doc first. Built incrementally, with milestones and acceptance criteria — not a hack."*
- *"Here's the meta-point I want to land: this did not take a vendor. It did not take a year. It took one capable assistant and a staff person who already understands CHPL's workflows."*
- *"That is the capability worth talking about. Not just this one application — the capacity to produce CHPL-specific software in a timeframe that used to be impossible for our in-house team."*

---

## Slide 7 — The capability keeps paying off (~1 min)

- *"If this were one project, it would still be useful. But the same toolchain produces more — and we're already designing the next."*
- *"'Hot Tickets': patrons subscribe to authors, subjects, or formats. When matching items hit our catalog, the system stages a one-click hold the patron can confirm. We do not auto-place — the patron stays in control."*
- *"Same Sierra integration. Same Datasette pattern. Same audit trail. Design is committed; the code follows shortly."*
- (Important — no ask here. Just showing the capability compounds.)

---

## Slide 8 — Stewardship (~1 min)

- *"What does it take to keep this running?"*
- *"The application itself: nothing — runs on existing CHPL infrastructure."*
- *"The vendor APIs: Sierra (already licensed), Open Library (free public API)."*
- *"The one piece worth flagging: the agentic coding assistant — Anthropic Claude — has been a personal expense up to now. There's a predictable fixed-fee tier — around $100 per seat per month, billed annually by invoice. **No credit card.**"*
- (Close on this exact line:) *"If we want this kind of capability to keep producing for CHPL, that's the one piece worth putting on a sustainable footing."*

> **Phrase that MUST survive editing: "annual invoice — no credit card."** This directly addresses fiscal's two known objections (unpredictable cost, prior credit-card fraud/abuse history at Ohio gov orgs).

---

## Slide 9 — Where this goes next (~1 min)

- *"Three things I'd flag as 'next' for this work."*
- *"First — take Suggest-a-Purchase to production for actual patrons. POC is proven; we know what's left."*
- *"Second — build the Hot Tickets MVP. Same toolchain, same model."*
- *"Third, and this is more open-ended — there are other projects of this shape. The toolchain compounds. Each project goes faster because the patterns are reused."*

**Verbal only — not on the slide:**
- *"Happy to talk specifics offline on putting the tooling on a predictable line item — it would help me keep building things like this."*

---

## Slide 10 — Q&A / appendix (backup only)

> Not advanced into during the normal flow. Pull up on demand:
> - BC vs. our-build detailed comparison table (from `bc-comparison-research.md`)
> - Architecture sketch (patron → bot → staff)
> - Screenshot gallery
> - Key decisions / capability moments from `llore-synthesis.md`

Likely Q&A topics to prepare for:
- "Why not push BiblioCommons to add these features?" — They won't (per-library customization is not their model). And the toolchain is what matters, not this one app.
- "What about data privacy / PII?" — patron_record_id only, no email/barcode stored; CSV-export sanitization; rate-limited login; full audit trail.
- "Who maintains it if Ray leaves?" — Open-source dependencies, conventional Python stack, 335 tests, design-docs-first means the next person can pick it up. (This is the honest answer; the talk should not overclaim succession-readiness.)
- "What's the actual time spent?" — be ready with a real number if asked.
- "Why $100/mo and not less?" — this matches Ray's actual usage tier (Anthropic Claude Max / Team Premium seat); lower tiers would constrain the work meaningfully.

---

## Pacing reminders

- Total target: 15 minutes including Q&A buffer.
- Demo segment is the centerpiece — protect 4–5 minutes for it.
- Slides 2–3 set up the "why build"; do not rush. If short on time elsewhere, trim slide 7.
- Slide 8 must end with the "annual invoice — no credit card" anchor and the closing line.
