# Speaker Notes — CHPL Leadership Presentation 2026-05-29

> 15 minutes. Senior leadership / department heads. Tone: confident, plainspoken.
> Framing: **agentic coding is a new in-house CHPL capability; Suggest-a-Purchase is the proof.**
> **No funding ask. No vendor comparison.** (This version supersedes the 2026-05-21 deck.)

---

## Slide 1 — Title + thesis (30s)

- On screen: **"Agentic Coding at CHPL — a New In-House Capability"** / subtitle *"demonstrated by Suggest-a-Purchase."*
- Speak the thesis directly: *"Agentic coding assistance has given CHPL the ability to build CHPL-specific software in-house, and fast. Today I want to show you the proof."*
- Brief acknowledgment: *"Some of you saw an earlier version of this at the April 24 stakeholder demo."*
- Frame what's coming: *"I'll show you what it does, how it got built, and what becomes possible next."*

---

## Slide 2 — The opportunity (~1 min)

> Replaces the old vendor-landscape slides. This is the entire "why leadership should care" setup — no vendor naming, no comparison.

- *"There's a whole class of software that's specific to how CHPL works — our workflows, our systems, our patrons."*
- *"Historically that kind of thing has been out of reach. It's too specific for an outside product to build for us, and it's been too big a lift for our in-house capacity to take on."*
- *"That math just changed. Agentic coding assistance makes it practical for one staff person to build production-quality, CHPL-specific software in a timeframe that used to be impossible."*
- (Pause — this is the strategic point. The rest of the talk makes it concrete.)

---

## Slide 3 — What I built (~1 min)

- *"Suggest-a-Purchase is a small, real application — it lets a patron recommend something for the collection."*
- *"Architecture in one sentence: a patron logs in with their library card, submits a request, an automated 'suggest-a-bot' enriches that request from Sierra and Open Library, and staff review through a Datasette table view they're already familiar with."*
- *"It's built entirely on tools CHPL already owns — Sierra, our existing servers, public APIs — and it sits alongside our existing systems."*
- Transition: *"Easier to show you than to describe — let me bring it up."*

---

## Slide 4 — DEMO (4–5 min)

> **(Not narration — this is the live demo. See `DEMO.md` § Walkthrough Script. The 2-minute embedded recording is the safety net if the live URL fails.)**

Beats (per Section 4 of the design spec):
- A — Patron login + submit live (45s)
- B — My Requests with seeded rows (30s)
- C — Staff Datasette view, 3 seeded requests: Yellowface, TheWomen, Amazon URL (2 min)
- D — Status update + audit row (45s)

If you start running long: drop beat D first, then truncate beat C narration.

---

## Slide 5 — How it got built (~1 min)

- *"I built this myself, with an agentic coding assistant — Anthropic Claude — as a pair."*
- *"340 automated tests. Design-doc first. Built incrementally, with milestones and acceptance criteria — not a hack."*
- *"Here's the meta-point I want to land: this was produced in-house, in weeks, by someone who already understands CHPL's workflows."*
- *"That capacity is the thing worth talking about — not just this one application, but the ability to produce CHPL-specific software on a timeline that used to be out of reach for our in-house team."*

---

## Slide 6 — The capability compounds (~1 min)

- *"If this were a one-off, it would still be useful. But the same toolchain produces more — and we're already designing the next one."*
- *"'Hot Tickets': patrons subscribe to authors, subjects, or formats. When matching items hit our catalog, the system stages a one-click hold the patron can confirm. We do not auto-place — the patron stays in control."*
- *"Same Sierra integration. Same Datasette pattern. Same audit trail. The design is committed; the code follows shortly."*
- (No ask here — just showing that the capability compounds.)

---

## Slide 7 — Where this goes next (~1 min)

- *"A couple of things I'd flag as 'next' for this work."*
- *"Build the Hot Tickets MVP — same toolchain, same model."*
- *"And more open-ended: there are other projects of this shape. The toolchain compounds — each project goes faster because the patterns get reused."*
- (End on the capability note — no ask.)

---

## Slide 8 — Q&A / appendix (backup only)

> Not advanced into during the normal flow. Pull up on demand:
> - Architecture sketch (patron → bot → staff)
> - Screenshot gallery
> - Key decisions / capability moments from `llore-synthesis.md`

Likely Q&A topics to prepare for:
- **"Don't we already have something like this in BiblioCommons?"** — Brief and respectful, *off the slides, only if asked:* *"BiblioCommons covers the basics well. This wasn't about replacing it — it was about proving we can build CHPL-specific tooling ourselves. The app is the proof, not a replacement."*
- **"What about data privacy / PII?"** — patron_record_id only, no email/barcode stored; CSV-export sanitization; rate-limited login; full audit trail.
- **"Who maintains it if Ray leaves?"** — Open-source dependencies, conventional Python stack, 340 tests, design-docs-first means the next person can pick it up. (Honest answer; don't overclaim succession-readiness.)
- **"What's the actual time spent?"** — be ready with a real number if asked.

---

## Pacing reminders

- Total target: 15 minutes including Q&A buffer.
- Demo segment is the centerpiece — protect 4–5 minutes for it.
- Slide 2 is the strategic spine; don't rush it. If short on time elsewhere, trim slide 6.
- **Close on the capability message — there is no funding ask anywhere in this version.**
