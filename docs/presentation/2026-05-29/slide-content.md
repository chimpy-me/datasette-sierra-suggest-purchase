# Slide Content — CHPL Leadership Presentation 2026-05-29

> **On-screen text only** — what the audience reads. The narration lives in
> `speaker-notes.md` and is *spoken*, not shown. Keep slides sparse: headline +
> a few short lines. Per-slide visual notes are in blockquotes.
>
> Framing: **agentic coding is a new in-house CHPL capability; Suggest-a-Purchase is the proof.**
> **No funding ask. No vendor comparison.**

---

## Slide 1 — Title

**Agentic Coding at CHPL**
*A new in-house capability — demonstrated by Suggest-a-Purchase*

> Visual: clean title slide. Presenter name + date in the footer.
> Optional: small CHPL mark. Nothing else competing with the title.

---

## Slide 2 — The opportunity

**The opportunity**

- A whole class of software is specific to *how CHPL works* — our workflows, our systems, our patrons
- Too specific for an outside product to build for us
- Too big a lift for our in-house capacity to take on
- **That math just changed.**
- Agentic coding makes production-quality, CHPL-specific software practical for one staff person to build — fast

> Visual: text-forward. Consider emphasizing "That math just changed" as the
> visual focal point (larger / accent color). This is the strategic spine — give it room.

---

## Slide 3 — Suggest-a-Purchase

**Suggest-a-Purchase**
*A patron recommends something for the collection.*

Patron logs in (library card)
→ submits a request
→ a "suggest-a-bot" enriches it from Sierra + Open Library
→ staff review in a familiar Datasette table

- Built entirely on tools CHPL already owns: Sierra, existing servers, public APIs
- Sits alongside existing systems

> Visual: a simple left-to-right flow diagram (Patron → Bot → Staff) is ideal here.
> If no diagram, the arrow-chain above reads fine as text.

---

## Slide 4 — Live demo

**Live demo**

> Visual: minimal — title only, or a single screenshot of the patron landing page
> as a holding frame. The app itself is the content.
> **Embed the 2-min recording here as the safety net** (plays if the live URL fails).

---

## Slide 5 — How it got built

**How it got built**

- Built in-house, in weeks
- Agentic coding assistant (Anthropic Claude) as a pair
- **340 automated tests**
- Design-doc first; built incrementally with milestones and acceptance criteria — not a hack

> **The capability is the story — not just this one app.**

> Visual: let "340 automated tests" carry weight (it's the credibility anchor).
> Closing line in accent treatment.

---

## Slide 6 — It compounds

**The capability compounds**

Already in design — **"Hot Tickets":**
- Patrons subscribe to authors, subjects, or formats
- Matching items hit the catalog → a one-click hold the patron confirms
- Never auto-placed — the patron stays in control

- Same Sierra integration. Same Datasette pattern. Same audit trail.
- Design committed; code follows shortly

> Visual: keep the "we do not auto-place" point visible — it's the trust point.

---

## Slide 7 — What's next

**Where this goes next**

- Build the Hot Tickets MVP — same toolchain, same model
- Other projects of this same shape
- Each one goes faster — the patterns get reused

> Visual: short list. End on the capability note. No ask.

---

## Slide 8 — Appendix (Q&A backup, not advanced into)

**Appendix**

- Architecture sketch (patron → bot → staff)
- Screenshot gallery
- Key decisions / capability moments

> Pull up on demand only. Q&A prep (BiblioCommons, PII, succession, time-spent)
> is in `speaker-notes.md` Slide 8 — keep it off the slide unless asked.
