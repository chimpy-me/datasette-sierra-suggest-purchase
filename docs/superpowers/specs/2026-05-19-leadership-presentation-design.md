# Thursday Leadership Presentation — Design

**Design date:** 2026-05-19 (Tuesday)
**Presentation date:** 2026-05-21 (Thursday)
**Audience:** CHPL senior leadership / department heads
**Length:** ~15 minutes
**Format:** Slide deck + screen recording + live demo (belt and suspenders)
**Author:** Ray Voelker

---

## 1. Goals

**Primary (informational showcase):** Show senior leadership that agentic coding assistance has become a real CHPL capability, using the working Suggest-a-Purchase application as the proof point.

**Secondary (soft, deferred):** Plant a fiscal-friendly ask for sustainable Anthropic Claude funding so the capability does not depend on personal out-of-pocket spend. Not the focus of the talk; framed as a stewardship line item, offered as an offline conversation.

**Tertiary (not the ask, but seeded):** Foreshadow that the same capability keeps producing — Hot Tickets is the next proof. Leadership leaves the room understanding more is possible, without being asked for anything beyond what is on slide 8.

## 2. Framing — Approach C: Strategic Capability

Three narrative arcs were considered during brainstorming:

- **A — Builder-centric** ("look what one person built in spare time"). Honest and personal. Rejected: foregrounding "spare time / personal effort" subtly undercuts the funding ask — if it sounds like a hobby project, fiscal will not put it on a line item.
- **B — Comparison-centric** ("what BiblioCommons can't do, and how we filled the gap"). Concrete and value-focused. Rejected as the spine: sets up an awkward vendor-versus-home-built tension with leadership that has a long BC relationship, and it buries the agentic-coding meta-story that is actually load-bearing for the ask.
- **C — Strategic-capability** ("agentic coding assistance is a new CHPL capability; Suggest-a-Purchase is the proof"). Selected. The funding ask lands inside a strategic frame, not as a one-off favor. BiblioCommons comparison appears as one concrete moment inside the demo, without becoming the spine.

The talk delivers Approach C with one BC-comparison segment woven into slides 2–3 and the demo (slide 5).

## 3. Slide outline (10 slides, ~15 min)

| # | Slide | ~Time | Purpose |
|---|---|---|---|
| 1 | **Title + thesis** | 30s | One sentence: *"Agentic coding assistance gives CHPL a new capability. Suggest-a-Purchase is the proof."* |
| 2 | **The landscape today** | 1m | BiblioCommons handles patron suggestions. It works. Here is what we get from it. No knock on BC. |
| 3 | **Where vendor solutions can't reach** | 1m | One-size-fits-many leaves CHPL-specific gaps: deep Sierra integration, our workflows, custom enrichment, audit granularity. Sets up the "why build." |
| 4 | **What we built — Suggest-a-Purchase** | 1m | One sketch: patron UI → request → suggest-a-bot enrichment → staff Datasette view. Reuse a screenshot. |
| 5 | **Demo** | 4–5m | Live, using the proven `DEMO.md` flow. Embedded recording is the safety net. See §4. |
| 6 | **How it got built** | 1m | One staffer + agentic coding (Anthropic Claude as pair). 335 tests. Built incrementally, design-doc first. Meta-point: this did not take a vendor or a year — it took a capable assistant and an iterative loop. |
| 7 | **The capability keeps paying off** | 1m | Hot Tickets — sibling product, same toolchain, same patterns. Foreshadows future without making a future ask. |
| 8 | **Stewardship — what it takes to keep running** | 1m | Predictable, modest run cost. See §5. |
| 9 | **Where this goes next** | 1m | Production rollout for patrons, Hot Tickets MVP, more projects this toolchain unlocks. Verbal close on the soft funding offer. |
| 10 | **Q&A / appendix** | (backup) | BC comparison table, architecture diagram, screenshot gallery — pull up on demand. |

## 4. Demo segment (slide 5, 4–5 min)

Reusing the proven `DEMO.md` flow from 2026-04-24, trimmed for leadership pacing (3 seeded requests instead of 5).

| Beat | Time | What happens | Narration |
|---|---|---|---|
| **A. Patron login + submit** | 45s | Log in as `12345678901234 / 1234` on the tailnet URL. Submit one free-text request live. | "This is what a patron sees — a few seconds, library card login, submit." |
| **B. My Requests** | 30s | Show the just-submitted row plus 5 seeded rows with statuses. | "They see exactly where their suggestion is. BiblioCommons gives them a confirmation; this gives them a status thread." |
| **C. Staff view in Datasette** | 2m | Log in as staff. Filter `bot_status = completed`. Walk **3 requests**: Yellowface (Open Library enrichment), TheWomen (catalog dedup), Amazon URL (URL → ISBN extraction). | One sentence per request matching `DEMO.md` script. Each demonstrates a specific bot capability BC cannot do. |
| **D. Status update + audit** | 45s | Live status change on one request; open `request_events` to show the audit row. | "Every change, every bot run, every login is captured. The part the auditors will ask about." |

**Trim vs. 2026-04-24 runbook:** 3 requests instead of 5. Free-text-only (request #2 in the original) and DOI extraction (request #4) move to Q&A material.

**Safety net:** record a 2-min clean version Wednesday with the same beats. If the live demo cannot bring up the tailnet URL, cut to recording and narrate over it. Embedded in the deck on slide 5, accessible from a single click.

## 5. Stewardship slide + soft ask (slides 8–9)

**Slide 8 — Stewardship: what it takes to keep running**

- **Application itself:** no ongoing software cost — runs on existing CHPL infrastructure (Datasette container model is intentionally cheap)
- **Vendor APIs:** Sierra (already licensed), Open Library (free public API)
- **Development tooling:** Anthropic Claude (the agentic coding assistant that built this). Currently absorbed personally.
  - Predictable fixed-fee tier exists (~$100/mo, **annual invoice — no credit card**) — fiscal-friendly line item
  - *"If we want this kind of capability to keep producing for CHPL, that's the one piece worth putting on a sustainable footing."*

**Slide 9 — Where this goes next** (close)

- Production rollout to patrons (Suggest-a-Purchase)
- Hot Tickets MVP (sibling product, same toolchain)
- More projects of this shape — the toolchain compounds
- **Verbal close (not on the slide):** *"Happy to talk specifics offline on putting the tooling on a predictable line item — it would help me keep building things like this."*

### Why this wording

1. **"Annual invoice — no credit card"** is the load-bearing phrase. It directly addresses fiscal's two known objections (unpredictable costs, prior credit-card fraud/abuse history at Ohio gov orgs) before they get raised.
2. **The ~$100/mo anchor** is roughly the Anthropic Claude Max / Team-heavy-use range — fits Ray's actual usage shape. Confirmed by Ray on 2026-05-19 during brainstorming.
3. **Verbal close on slide 9, not slide 8 text.** Keeps the ask present but does not centerpiece it. Leadership can take up the offer or not.
4. **Not comparing to BC's price.** Tempting, but sets up vendor tension that the talk's framing deliberately avoids.

## 6. Prep schedule (2 days)

### Tuesday (2026-05-19, after this design session)

1. Commit this design spec to the repo
2. Dispatch a research subagent for **BiblioCommons** Suggest-a-Purchase product docs (for slides 2–3 comparison points + appendix slide 10)
3. Draft speaker notes for slides 1–4 + 6–9 via `daia`
4. `daia-batch llore/` over the 10 design docs → one synthesis for backup-slide / Q&A material
5. Capture fresh screenshots from a clean `demo-preflight.sh` run

### Wednesday (2026-05-20)

1. Assemble the deck (10 slides) with screenshots
2. Record the 2-min screen demo (the safety-net recording embedded on slide 5)
3. Full rehearsal — time the 15 min, especially the demo segment to 4–5 min
4. Verify the $100/mo + invoice phrasing against Anthropic's current published Team/Max pricing; adjust if needed
5. Confirm tailnet URL is healthy on demo machine

### Thursday morning (2026-05-21)

1. `demo-preflight.sh` ~30 min before the talk
2. Confirm projector compat: recording plays, slide aspect ratio is right
3. One last dry-run of the 4 demo beats

## 7. Where daia earns its keep on this prep

The `using-daia-offload` skill routes tolerant work to the local model on `daia-ts`. For this prep specifically:

| Prep task | Tool | Why |
|---|---|---|
| Speaker notes for slides 1–4, 6–9 | `daia` (default `gpt-oss:20b`) | Tolerant prose drafting; Ray will edit, but a first pass saves time |
| Spec / outline body sections | `daia` with section-intent system prompt | Pattern from the skill's "Drafting spec section first drafts" |
| Digest `llore/` design docs | `daia-batch llore/ '...' --out /tmp/sap-digests` then synthesis call over the sidecars | Map-then-reduce. Produces concise backup-slide / Q&A material from 10 docs |
| Pull BC product docs + comparison points | **Research subagent** with daia-inside prompt template (from the skill) | External research; keeps the main session context clean; subagent uses daia for any large doc reads |
| "What's changed since 04-24 demo" summary | `daia` against `git log --since 2026-04-24` output | Slide 9 "where this goes next" is grounded in actual recent work |
| Commit subjects for prep work | `daia-draft-subject` | One-line conventional-commit subjects from staged diffs |

**Not for:** editing slides directly; reviewing application code for bugs (calibration not yet confirmed safe for diff bug-review at Q4_K_M); generating demo narration verbatim — Ray will iterate that.

**Expected token savings:** the `llore/` digest alone is ~10 design docs; feeding them through Claude directly would burn ~50–100K input tokens. `daia-batch` keeps that off the meter.

## 8. Risk register

| Risk | Mitigation |
|---|---|
| Live demo fails on the day (network, tailnet URL, Sierra) | Embedded 2-min recording on slide 5; cut to it and narrate |
| Projector cannot play embedded video | Render recording as animated GIF or screenshot sequence as a fallback inside the deck |
| Funding question pushed harder than expected in the room | Hold the verbal close offer; do not negotiate specifics on the spot |
| Leadership reads BC-comparison segments as "replace BC" | Tighten slide 3 wording to "complement / where BC's model cannot reach"; rehearse it explicitly |
| Anthropic published pricing diverges from the $100/mo anchor | Verify on Wednesday before deck finalization; adjust slide 8 number to match |
| Going over 15 min | The 3-request demo trim is the main pacing lever; further trims at slides 7 (Hot Tickets) and 10 (skip appendix) |

## 9. Open items to resolve during prep

- Verify Anthropic Team/Max plan invoice / PO availability for Ohio gov orgs (Wednesday)
- Confirm exact $/mo for the right tier given Ray's actual usage (Wednesday)
- BiblioCommons product docs research deliverable (Tuesday, subagent)
- `demo-preflight.sh` smoke test result (Tuesday)
- Confirm seeded demo DB still produces the 3 chosen requests with expected enrichment (Tuesday)

## 10. Out of scope

- Production rollout plan (mentioned on slide 9, not designed here)
- Hot Tickets MVP plan (separate spec at `docs/superpowers/specs/2026-05-11-hot-tickets-design.md`)
- suggest-a-bot M4 (LLM input refinement) — referenced as future, not detailed
- Any deeper BC comparison than what fits on slides 2–3 and appendix slide 10

## 11. Success criteria

The talk lands if at the end of 15 minutes:

1. Senior leadership can repeat back the thesis: *"Agentic coding assistance is a real capability at CHPL, and Suggest-a-Purchase proves it."*
2. At least one leader engages on the offline funding conversation, or signals they will follow up
3. No one in the room thinks the talk was about replacing BiblioCommons
4. The Hot Tickets foreshadow registers as "of course there's more coming" rather than as another ask
