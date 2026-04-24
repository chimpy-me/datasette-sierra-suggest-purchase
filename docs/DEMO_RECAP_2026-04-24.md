# Demo Recap — 2026-04-24

**Stakeholder demo of Suggest-a-Purchase (Datasette + Sierra ILS)**
Ray Voelker · CHPL · 2026-04-24

---

## TL;DR

The demo landed. Stakeholders liked what they saw, immediately started riffing on where it could go (Amazon/Ingram hooks, automated holds, selector dogfooding), and signed off on the next step: a polished, non-tailnet-locked walkthrough for Holbrook Sample (Technology & Logistics Director), with the working group expanded to include Somalia, Caitlyn, Sean, and Trisha.

The tool was described in the room as:

> *"A perfect thing to start with — it's not mission critical. It's additive."*
>
> *"Flying the plane while building it — but on guard rails. Exciting, not scary."*

---

## What was shown

We walked the script in `DEMO.md`: public URL (tailnet-scoped), patron flow end-to-end, staff flow end-to-end, and a quick look at the audit trail. All five seeded requests were used to illustrate distinct capabilities of the bot pipeline.

### 1. Patron login

Library-card + PIN, verified against Sierra (fake-Sierra in dev, real Sierra-ready). No new accounts to create.

![Patron login](screenshots/patron_login.png)

### 2. Patron submission — plain English, any format

Customers describe what they want however they want to. No ISBN required, no exact title required. A DOI or Amazon URL pasted in is also fine — the bot handles it.

![Patron submission form](screenshots/patron_form.png)

### 3. My Requests — real-time status

Patrons can check back and see where their request is: **new → in review → ordered / declined / duplicate-or-already-owned**. This answers the single most common patron question ("did you get it? what happened?") without a staff email.

![My Requests](screenshots/patron_my_requests.png)

### 4. Staff login

Local staff accounts (PBKDF2-hashed, auto-provisioned from `STAFF_ADMIN_PASSWORD`). CSRF + rate limiting + audit-logged.

![Staff login](screenshots/staff_login.png)

### 5. Staff review — the Datasette table the audience already knows

Filtered to `bot_status = completed` and walked through each seeded example:

| # | Demo request | What the bot did |
| --- | --- | --- |
| 1 | *Yellowface* | Pulled real title/author/publish year from Open Library. Selector doesn't have to look it up. |
| 2 | Free-text, no identifier | Today this falls to the selector. **M4 input refinement** will close this gap. |
| 3 | *The Women* | Bot checked our catalog — **we already own it**. Duplicate caught before it hits the order queue. |
| 4 | DOI | Identifier extraction works for scholarly material, not just books. |
| 5 | Amazon URL | Patron pasted a link. Bot pulled the ISBN from the URL and enriched from Open Library. |

One request was moved from `new → in_review` live so the room could see the state change and the matching row drop into `request_events`.

![Staff table](screenshots/staff_table.png)

### 6. The audit trail, briefly

Every status change, every bot run, every login — captured in `request_events` / `bot_runs` / `login_attempts`. This is the answer to "how do we know what happened and when?" and it was noted as a real advantage over the ad-hoc reports CHPL has today.

---

## What the room got excited about

The conversation after the walkthrough was where the value showed up. Paraphrased highlights:

### "The Holy Grail is having holds placed."

The natural extension — once the bot has matched a request to a catalog record, it could place the hold for the patron automatically. The room agreed this is clearly reachable with what's already built; just a deliberate next milestone.

> *"That would make so many people happy. And it seems very doable right now."*

### Amazon / Ingram / vendor-API hooks

Riff from the Materials Selection side: the tool could eventually pipe suggestions into a selector's actual order flow — pulling prices from Ingram, building a pre-populated cart, etc.

Consensus in the room: **stop short of auto-ordering.** The value is in presenting the option with the research done; the selector still makes the buy decision. Third-party sellers, licensing, and vendor preferences are judgment calls, not automation targets.

### Selector dogfooding as the rollout strategy

The rollout plan that emerged, without needing to be proposed: **let selectors use the tool internally first.** Have them submit pretend patron requests, walk the flow, and document pain points. Fold that feedback back in. Continuous loop.

> *"That used to be a really hard thing to do — a lot of planning, a lot of meetings. We can streamline a lot of that now."*

### Selector checkpoints

Directly from the Materials Selection manager: selectors should be able to **configure where the bot stops.** Some will want "bot enriches, I decide everything." Others will be comfortable with "bot places the hold unless it's flagged." That configurability is a real product decision to make — and it's the thing that makes this tool genuinely useful across different selector workflows rather than one-size-fits-all.

---

## Concerns that came up (and are worth writing down)

### Community fragmentation

Real concern, worth noting: if every library Vibe-codes its own bespoke tool, the shared-product experience that held the community together gets thinner. The proposed answer in the room was **strong open standards** for record exchange — so bespoke tools can still interoperate even when they aren't the same product.

### Vendor relationships

Broader context the demo kicked off: the recent IUG conference made clear that Triple I is steering Sierra customers toward Polaris, OCLC's pricing pressure isn't letting up, and the "be the customer" safety guarantee has gotten weaker over the last few years (orange boy reference). The framing Ray landed on:

> *"I don't want to kill the vendors. I want them to behave better — to be good stewards. But the pressure to build rather than buy is real now, and it wasn't a year ago."*

### "The environmental cost" pushback

One attendee at the IUG conference was flatly anti-AI on environmental grounds. Worth being ready for: the counter isn't "it's fine," it's "it's becoming a commodity, shrinking per-query, and the efficiency gains on our side offset part of the load." Acknowledge the concern, don't hand-wave it.

---

## Sidebar: the Data Lake / DuckLake conversation

After the Suggest-a-Purchase demo wrapped, Ray walked through the IUG pre-conference talk on the **data lake** side project — Parquet + DuckLake + Sierra Mark-record pipeline, with plans to feed OverDrive, circulation transactions, door counts, and Counter 5 reports into the same store.

This is a separate track from Suggest-a-Purchase but philosophically linked: **own your data, use open formats, snapshot with provenance, don't rent your own catalog back from a vendor.** The connection for stakeholders: Suggest-a-Purchase is the customer-facing proof; the data lake is the analytics-facing proof. Same thesis, different surface.

---

## Next steps agreed in the room

1. **Polished demo for Holbrook Sample (Technology & Logistics Director).** Ray to set up a non-tailnet-locked instance he can actually click around in. Until then, share the executive summary + README (the screenshots alone carry the idea for a non-developer audience).
2. **Expand the working group.** Loop in Somalia (CS grad, well-suited to help extend the tool), Caitlyn, Sean, and Trisha. Keep the conversations small and frequent rather than big-and-rare.
3. **Selector pilot.** Have one or two selectors dogfood the tool — submit as pretend patrons, work the flow, report pain points. That feedback drives M4 and the selector-checkpoint configurability.
4. **Keep building.** Near-term technical milestones unchanged:
   - **M4** — LLM input refinement (closes the gap demonstrated by seeded request #2)
   - **Consortium check** — OhioLINK / SearchOhio availability
   - **Selection guidance** — LLM-generated staff-facing assessments
   - *Stretch:* automated hold placement with selector-configurable checkpoints

---

## Appendix: meeting metadata

- **Date:** 2026-04-24, morning
- **Attendees:** Ray Voelker, Ray's manager, Materials Selection & Acquisition Manager
- **Format:** ~5-minute live demo, ~30-minute discussion, ~15-minute data-lake sidebar
- **Source transcript:** Google Doc, "Apr 24 at 9:15 AM" (Drive)
- **Runbook used:** [`DEMO.md`](../DEMO.md)
- **Companion document:** [`docs/EXECUTIVE_SUMMARY.md`](EXECUTIVE_SUMMARY.md)
