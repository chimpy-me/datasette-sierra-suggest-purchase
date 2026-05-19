# Thursday Leadership Presentation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a 15-minute Thursday (2026-05-21) presentation for CHPL senior leadership that lands the thesis *"agentic coding assistance gives CHPL a new capability; Suggest-a-Purchase is the proof"* and plants a fiscal-friendly soft ask for sustainable Anthropic Claude funding.

**Architecture:** All prep artifacts (speaker notes, BC research, llore synthesis, screenshots, screen recording) live under `docs/presentation/2026-05-21/` in this repo. The deck file itself lives in Ray's preferred slide tool (external). Daia routes tolerant drafting and bulk reading to the local model on `daia-ts`; a research subagent handles BiblioCommons product-doc lookup.

**Tech Stack:**
- `daia` CLI (`~/claude/scripts/daia`) — local-model offload over tailnet
- `daia-batch` — map-then-reduce digest of multiple files
- `daia-draft-subject` — commit-subject drafting from staged diff
- Research subagent (`general-purpose` agent type) with daia-inside prompt template
- `./scripts/demo-preflight.sh` / `demo-teardown.sh` — proven from 2026-04-24 demo
- Slide tool — TBD by Ray (Google Slides / Keynote / LibreOffice Impress)
- Screen recording tool — TBD by Ray (`kazam` / OBS / built-in)

**Spec reference:** `docs/superpowers/specs/2026-05-19-leadership-presentation-design.md`

---

## Phase 1 — Tuesday (2026-05-19, after this plan is written)

### Task 1: Create the prep-artifacts directory

**Files:**
- Create: `docs/presentation/2026-05-21/.gitkeep`

- [ ] **Step 1: Make the directory and add a placeholder**

```bash
mkdir -p docs/presentation/2026-05-21/screenshots
touch docs/presentation/2026-05-21/.gitkeep
```

- [ ] **Step 2: Commit**

```bash
git add docs/presentation/2026-05-21/.gitkeep
git commit -m "docs(presentation): scaffold 2026-05-21 prep directory"
```

---

### Task 2: Dispatch the BiblioCommons research subagent

**Files:**
- Create: `docs/presentation/2026-05-21/bc-comparison-research.md` (written by the subagent's output)

**Subagent type:** `general-purpose`

- [ ] **Step 1: Dispatch the agent with this exact prompt**

```
You are researching BiblioCommons' patron-facing "suggest a purchase" (or
"request a purchase" / "purchase suggestion") product. The deliverable is a
markdown comparison document that will inform slides 2-3 and a Q&A appendix slide
of a 15-min senior-leadership presentation.

Context: CHPL uses BiblioCommons today for patron purchase suggestions. We have
built a complementary in-house application (Datasette + Sierra) with an
automated enrichment bot (Open Library, Sierra catalog dedup, ISBN/DOI/URL
extraction). The presentation positions our build as filling gaps the vendor
cannot customize for CHPL — NOT as a BC replacement. The narrative must be
respectful of BC.

What to find:
1. What does BC's suggest-a-purchase product do for patrons? (UX, fields, flow)
2. What does it do for selectors / staff? (review queue, statuses, integrations)
3. Where is it integrated with the underlying ILS (Sierra)? What's the depth
   of that integration?
4. What audit / event trail does it produce?
5. What enrichment does it do automatically (ISBN/DOI/URL extraction,
   metadata lookups, dedup against existing catalog)?
6. What customization knobs does BC expose to libraries vs. what is fixed?
7. Any public pricing / licensing info? (do not speculate; only what's
   published)

Sources to prefer:
- BiblioCommons' own product pages and docs
- CHPL's actual BC instance if publicly inspectable (https://chpl.bibliocommons.com)
- Public library blog posts / case studies on BC implementations
- BC release notes / changelogs

Tooling:
- For any single page > 50KB or > 1000 lines of source, prefer
  `daia 'summarize: <what you need>' < <file>` over reading directly.
- Use WebFetch for product pages.
- Before recommending a comparison point, verify it against the source.
  Do not assert capabilities BC does or does not have without a citation.

Output: write the deliverable to
docs/presentation/2026-05-21/bc-comparison-research.md with this shape:

# BiblioCommons Suggest-a-Purchase — Comparison Notes

## What BC does well (slide 2 material)
- bullet, with source link
- ...

## Where BC's one-size-fits-many model cannot reach (slide 3 material)
- gap, with source link or 'no public evidence found'
- ...

## Detailed comparison table (appendix slide 10)
| Capability | BiblioCommons | Our build |
|---|---|---|
| ... | ... | ... |

## Sources consulted
- URL — what it covered
- ...

## Confidence + gaps
- Brief note on what is well-grounded vs. inferred vs. unknown.

Limits:
- Do NOT make code changes anywhere in the repo.
- Do NOT speculate beyond what sources support; mark unknowns explicitly.
- Stop and ask if you cannot find authoritative public docs after 6+ fetches.
```

- [ ] **Step 2: Review the agent's output for accuracy**

Open `docs/presentation/2026-05-21/bc-comparison-research.md`. Spot-check at least 2 cited URLs. Flag any claim presented without a source.

- [ ] **Step 3: Commit**

```bash
git add docs/presentation/2026-05-21/bc-comparison-research.md
git commit -m "docs(presentation): add BiblioCommons comparison research"
```

---

### Task 3: Digest llore/ design docs via daia-batch

**Files:**
- Create: `/tmp/sap-llore-digests/` (sidecar `.daia.md` per llore doc)
- Create: `docs/presentation/2026-05-21/llore-synthesis.md`

- [ ] **Step 1: Map — produce per-file digests**

```bash
cd ~/datasette-sierra-suggest-purchase
mkdir -p /tmp/sap-llore-digests
daia-batch llore/ \
  'Distill: 1-2 decisions, the reasoning, and any cross-references to other docs. Under 150 words.' \
  --out /tmp/sap-llore-digests
```

Expected: one `<docname>.daia.md` file in `/tmp/sap-llore-digests/` per source doc in `llore/`. Resumable via the same `--out` if interrupted.

- [ ] **Step 2: Reduce — synthesize the digests**

```bash
cat /tmp/sap-llore-digests/*.daia.md | daia --model gemma4:31b \
  'Survey these design-doc digests for a senior-leadership presentation.
   Produce:
   - 3-5 "what the project decided and why" bullets suitable for an appendix slide
   - 2-3 capability moments worth surfacing in a Q&A (e.g., evidence packets, catalog dedup, OL enrichment)
   - Any stale decisions or open questions worth flagging before the talk
   Output in three labeled sections. Under 400 words total.' \
  > docs/presentation/2026-05-21/llore-synthesis.md
```

Expected: a ~400-word synthesis ready as Q&A / appendix material.

- [ ] **Step 3: Inspect output for plausibility**

```bash
wc -l docs/presentation/2026-05-21/llore-synthesis.md
head -50 docs/presentation/2026-05-21/llore-synthesis.md
```

Expected: file is 30-80 lines. Bullets look coherent. If any bullet names a symbol/file/decision suspiciously, verify against the actual `llore/` doc before trusting it on a slide.

- [ ] **Step 4: Commit**

```bash
git add docs/presentation/2026-05-21/llore-synthesis.md
git commit -m "docs(presentation): add llore design-doc synthesis (daia-routed)"
```

---

### Task 4: Capture fresh demo screenshots

**Files:**
- Create: `docs/presentation/2026-05-21/screenshots/*.png` (5 images)

- [ ] **Step 1: Bring up a clean demo**

```bash
cd ~/datasette-sierra-suggest-purchase
export STAFF_ADMIN_PASSWORD=<set-this>
./scripts/demo-preflight.sh
```

Expected: preflight finishes in ~10s; logs land in `.demo-logs/`.

- [ ] **Step 2: Capture five screenshots**

Open `http://127.0.0.1:8001/suggest-purchase` (local — tailnet URL not needed for screenshots). Take these:

1. `01-patron-login.png` — login form
2. `02-patron-submit.png` — submission form mid-fill
3. `03-patron-my-requests.png` — My Requests page with seeded rows
4. `04-staff-table.png` — Datasette staff view, filtered `bot_status = completed`
5. `05-staff-detail.png` — one expanded request row showing OL enrichment fields (use the Yellowface request)

Save into `docs/presentation/2026-05-21/screenshots/` with the names above.

- [ ] **Step 3: Tear the demo down**

```bash
./scripts/demo-teardown.sh
```

- [ ] **Step 4: Commit screenshots**

```bash
git add docs/presentation/2026-05-21/screenshots/*.png
git commit -m "docs(presentation): add 2026-05-21 demo screenshots"
```

---

### Task 5: Draft speaker notes for slides 1–4

**Files:**
- Create: `docs/presentation/2026-05-21/speaker-notes.md`

- [ ] **Step 1: Draft slides 1–4 notes via daia**

```bash
cd ~/datasette-sierra-suggest-purchase
daia --system 'You are drafting speaker notes for a 15-minute senior-leadership
presentation at a public library (CHPL). Audience: department heads + senior
leadership. Tone: confident, plainspoken, respectful of existing vendor
(BiblioCommons). Output markdown with one ## heading per slide and 3-5
bullets per slide. No preamble, no fences.' \
  "Slide 1 — Title + thesis. Thesis: 'Agentic coding assistance gives CHPL a
new capability. Suggest-a-Purchase is the proof.' 30 seconds.

Slide 2 — The landscape today. CHPL uses BiblioCommons for patron purchase
suggestions. It works. Quickly summarize what we get from BC (do not
disparage). ~1 min.

Slide 3 — Where vendor solutions can't reach. One-size-fits-many leaves
CHPL-specific gaps: deep Sierra integration, our workflows, custom
enrichment, audit granularity. Set up the 'why build' without trashing BC.
~1 min.

Slide 4 — What we built — Suggest-a-Purchase. One-sentence architecture:
patron UI -> request -> suggest-a-bot enrichment -> staff Datasette view.
~1 min." \
  > docs/presentation/2026-05-21/speaker-notes.md
```

- [ ] **Step 2: Read and refine inline**

Open `docs/presentation/2026-05-21/speaker-notes.md`. Edit each slide's bullets — tighten language, swap any phrasing that sounds AI-flat or condescending, fill in CHPL-specific details (department names, real volume numbers if you have them) where the draft was generic.

- [ ] **Step 3: Cross-check against BC research**

Open the BC research from Task 2. For slides 2-3, replace any generic claim with a specific evidence-backed one from the research doc. Cite the BC capability in the speaker note even though the slide is short.

---

### Task 6: Draft speaker notes for slides 6–9

**Files:**
- Modify: `docs/presentation/2026-05-21/speaker-notes.md` (append)

- [ ] **Step 1: Draft slides 6–9 notes via daia**

```bash
daia --system 'You are drafting speaker notes for the back half of a senior-
leadership presentation at CHPL. Tone: confident, plainspoken. Tertiary aim
is a soft ask for sustainable Anthropic Claude funding — fiscal-friendly,
annual-invoice, NOT credit-card. Output markdown with one ## heading per
slide and 3-5 bullets per slide. No preamble, no fences.' \
  "Slide 6 — How it got built. One staffer + agentic coding assistant
(Anthropic Claude). 335 tests. Built incrementally, design-doc first. Meta-
point: this did not take a vendor or a year — it took a capable assistant
plus an iterative loop. ~1 min.

Slide 7 — The capability keeps paying off. Hot Tickets is the sibling
product: patrons subscribe to authors/subjects, system stages 1-click holds
when matching items arrive. Same toolchain, same patterns. Foreshadow
without making an ask here. ~1 min.

Slide 8 — Stewardship. What it takes to keep running.
- Application itself: no ongoing software cost; runs on existing CHPL
  infrastructure.
- Vendor APIs: Sierra (already licensed), Open Library (free public API).
- Development tooling: Anthropic Claude. Currently absorbed personally by Ray.
  - Predictable fixed-fee tier exists (~\$100/mo, annual invoice — NO CREDIT
    CARD). Fiscal-friendly line item.
  - Close the slide with the line: 'If we want this kind of capability to
    keep producing for CHPL, that is the one piece worth putting on a
    sustainable footing.' ~1 min.

Slide 9 — Where this goes next.
- Production rollout to patrons (Suggest-a-Purchase).
- Hot Tickets MVP (sibling product, same toolchain).
- More projects of this shape — the toolchain compounds.
- Verbal close (NOT on the slide): 'Happy to talk specifics offline on
  putting the tooling on a predictable line item — it would help me keep
  building things like this.' ~1 min." \
  >> docs/presentation/2026-05-21/speaker-notes.md
```

- [ ] **Step 2: Edit slide 8 carefully**

The two load-bearing phrases for slide 8 — *"annual invoice — no credit card"* and the *~$100/mo* anchor — MUST survive into the final draft. Verify both are present. If daia paraphrased them away, restore the exact phrasing.

- [ ] **Step 3: Edit slide 9 verbal close**

The verbal close MUST stay in the speaker notes but should be marked clearly as "**verbal only — not on the slide**". Verify daia did not promote it onto the slide.

- [ ] **Step 4: Commit speaker notes**

```bash
git add docs/presentation/2026-05-21/speaker-notes.md
git commit -m "docs(presentation): add speaker notes for all 10 slides"
```

---

### Task 7: Draft "what has changed since 04-24 demo" summary

**Files:**
- Create: `docs/presentation/2026-05-21/since-april-demo.md`

- [ ] **Step 1: Pipe `git log` since the 04-24 demo through daia**

```bash
cd ~/datasette-sierra-suggest-purchase
git log --since 2026-04-24 --pretty=format:'%h %s%n%b%n---' | \
  daia 'List the meaningful changes shipped since the 04-24 stakeholder
demo. Group by theme (e.g., Open Library enrichment, security hardening,
demo infrastructure, Hot Tickets design). Skip pure formatting commits.
Output as markdown bullets under theme headings. Under 250 words.' \
  > docs/presentation/2026-05-21/since-april-demo.md
```

- [ ] **Step 2: Inspect the output**

```bash
cat docs/presentation/2026-05-21/since-april-demo.md
```

Expected: 4-6 theme sections, each with 2-4 bullets. If a "Hot Tickets" section appears, that's slide 7 material.

- [ ] **Step 3: Commit**

```bash
git add docs/presentation/2026-05-21/since-april-demo.md
git commit -m "docs(presentation): summarize work since 2026-04-24 demo"
```

---

## Phase 2 — Wednesday (2026-05-20)

### Task 8: Verify Anthropic Claude pricing for slide 8

**Files:**
- Modify: `docs/presentation/2026-05-21/speaker-notes.md` (slide 8 section, if number needs adjusting)

- [ ] **Step 1: Check current pricing on anthropic.com**

Open `https://www.anthropic.com/pricing` in a browser. Note the published tiers:
- Claude Pro (individual, monthly)
- Claude Max (individual, heavier-use, monthly)
- Claude Team (organizational, billed annually — relevant for "annual invoice")
- Claude Enterprise (custom)

- [ ] **Step 2: Confirm invoice / PO availability**

For the Team or Enterprise tier, confirm that annual invoicing without a credit card is available. If unclear, send a one-line note to Anthropic sales (or check their billing FAQ).

- [ ] **Step 3: Adjust slide 8 number if needed**

If the right tier for Ray's actual usage diverges meaningfully from ~$100/mo, edit `speaker-notes.md` slide 8 bullets to match. Keep the *"annual invoice — no credit card"* phrasing intact.

- [ ] **Step 4: Commit any adjustment**

```bash
# Only if you changed the file
git add docs/presentation/2026-05-21/speaker-notes.md
SUBJECT=$(git diff --cached | daia-draft-subject)
git commit -m "$SUBJECT"
```

If no change needed, skip the commit.

---

### Task 9: Assemble the deck

**Files:**
- External: the slide deck file (Ray's chosen tool)

- [ ] **Step 1: Create the deck file**

In Ray's preferred slide tool (Google Slides / Keynote / LibreOffice Impress), create a new deck titled `CHPL Leadership — Suggest-a-Purchase — 2026-05-21`.

- [ ] **Step 2: Build 10 slides per the spec outline**

Use the per-slide bullets from `speaker-notes.md` as slide body content. Pull in:
- Screenshots from `docs/presentation/2026-05-21/screenshots/` for slides 4, 5, 10
- BC comparison points from `bc-comparison-research.md` for slides 2-3 and appendix slide 10
- Hot Tickets sketch (text only OK) for slide 7

Slide 5 stays mostly empty visually — the live demo is the content, with a single screenshot fallback.

- [ ] **Step 3: Add the safety-net recording placeholder on slide 5**

Leave a clearly marked placeholder ("recording goes here") — Task 10 will populate it.

- [ ] **Step 4: Add slide 10 as an appendix**

Slide 10 should be hidden / not-advanced-into during normal flow but available if Q&A asks for detail. Include:
- BC vs. our-build comparison table (from `bc-comparison-research.md`)
- Architecture sketch (patron → bot → staff)
- Screenshot gallery

---

### Task 10: Record the 2-minute safety-net demo

**Files:**
- Create: `docs/presentation/2026-05-21/demo-recording.mp4` (or `.webm`)

- [ ] **Step 1: Bring up the demo cleanly**

```bash
cd ~/datasette-sierra-suggest-purchase
export STAFF_ADMIN_PASSWORD=<same-as-Task-4>
./scripts/demo-preflight.sh
```

- [ ] **Step 2: Start screen recording**

Use Ray's screen-recording tool of choice. Target ~2 minutes of clean footage at a resolution that plays well in slides (1920×1080 is safe). Capture audio if narrating live; otherwise plan to narrate over a silent recording.

- [ ] **Step 3: Record the same 4 beats from `DEMO.md` §4**

Beat A: patron login + submit (45s)
Beat B: My Requests (30s)
Beat C: staff view, 3 requests — Yellowface, TheWomen, Amazon URL (2m if narrated; ~30s silent)
Beat D: status update + audit (45s)

Trim total to 2-3 min if needed. The recording is the safety net, not the main act.

- [ ] **Step 4: Save and embed**

Save the recording to `docs/presentation/2026-05-21/demo-recording.mp4`. Embed it in slide 5 of the deck (the placeholder from Task 9).

- [ ] **Step 5: Tear down + commit**

```bash
./scripts/demo-teardown.sh
git add docs/presentation/2026-05-21/demo-recording.mp4
git commit -m "docs(presentation): add safety-net demo recording"
```

**Note:** The `.mp4` may be larger than typical commits. If the repo's pre-commit hook blocks it as oversized, either: (a) git-lfs it, or (b) keep it local-only and update the deck's link to a file:// path or a CHPL share. Decide per the repo's existing convention — there are no `.mp4` precedents in this repo at time of writing.

---

### Task 11: Full rehearsal with timing

**Files:** none modified — note-taking only

- [ ] **Step 1: Set up a clean dry-run environment**

```bash
cd ~/datasette-sierra-suggest-purchase
export STAFF_ADMIN_PASSWORD=<same>
./scripts/demo-preflight.sh
```

Open the deck on a second monitor or window.

- [ ] **Step 2: Rehearse the full 15 minutes with a stopwatch**

Time each slide. Record where you over / under run. Pay specific attention to:
- Slide 5 demo segment: target 4-5 min. If it runs long, drop the audit-trail close (beat D) first.
- Slides 2-3 BC framing: must not sound like a knock on BC. Re-rehearse if it does.
- Slide 8 funding section: the "annual invoice — no credit card" phrase must land cleanly.

- [ ] **Step 3: Note adjustments**

In `docs/presentation/2026-05-21/rehearsal-notes.md` (create it), list:
- Slides that ran long / short
- Phrasing that felt wrong
- Demo beats that need re-ordering

- [ ] **Step 4: Apply adjustments to speaker-notes + deck**

Edit both files based on rehearsal-notes findings.

- [ ] **Step 5: Tear down + commit notes**

```bash
./scripts/demo-teardown.sh
git add docs/presentation/2026-05-21/rehearsal-notes.md docs/presentation/2026-05-21/speaker-notes.md
git commit -m "docs(presentation): rehearsal adjustments to speaker notes"
```

---

## Phase 3 — Thursday morning (2026-05-21)

### Task 12: Pre-talk demo-preflight smoke

**Files:** none — operational check

- [ ] **Step 1: ~30 min before the talk, bring the demo up**

```bash
cd ~/datasette-sierra-suggest-purchase
export STAFF_ADMIN_PASSWORD=<same>
./scripts/demo-preflight.sh
```

- [ ] **Step 2: Verify the URLs respond**

```bash
curl -sf https://ray-desktop-ts.tail32b82.ts.net/suggest-purchase > /dev/null && echo "tailnet URL OK" || echo "TAILNET URL FAILED"
curl -sf http://127.0.0.1:8001/suggest-purchase > /dev/null && echo "local URL OK" || echo "LOCAL URL FAILED"
```

Expected: both OK. If tailnet fails, fall back to local URL on the laptop browser (`DEMO.md` already documents this fallback).

- [ ] **Step 3: Reset rate limits as a precaution**

```bash
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('suggest_purchase.db'); c.execute('DELETE FROM login_attempts'); c.commit()"
```

---

### Task 13: Projector / display compatibility check

**Files:** none — operational check

- [ ] **Step 1: Connect to the meeting room display ahead of time**

Plug in. Verify:
- Slide aspect ratio renders correctly (no cropped edges)
- The embedded recording on slide 5 plays with audio
- Demo browser window is readable from the back of the room (zoom font size if needed)

- [ ] **Step 2: Have the deck and recording accessible offline**

If the meeting space loses Wi-Fi, the deck and recording should still play. Confirm both work without network.

- [ ] **Step 3: Confirm the laptop will not sleep mid-talk**

```bash
# If using GNOME / Cinnamon / KDE — disable lock + sleep for the talk duration
gsettings set org.gnome.desktop.session idle-delay 0  # or your DE's equivalent
```

Revert after the talk.

---

### Task 14: Final demo dry-run

**Files:** none — final check

- [ ] **Step 1: Walk through the 4 demo beats one more time**

Beat A: patron login + submit  
Beat B: My Requests  
Beat C: staff view, 3 requests  
Beat D: status update + audit

Time it. If over 5 min, you know which beat to trim live (drop D first, then truncate C narration).

- [ ] **Step 2: Confirm the verbal close is locked in**

Say out loud: *"Happy to talk specifics offline on putting the tooling on a predictable line item — it would help me keep building things like this."* It should feel natural. If it doesn't, edit until it does.

- [ ] **Step 3: Deep breath. Walk into the room.**

---

## Post-talk (optional, but valued)

### Task 15: Capture a follow-up entry in the llore directory

**Files:**
- Create: `llore/11_2026-05-21-leadership-presentation-recap.md`

- [ ] **Step 1: Record what happened**

After the talk, draft a recap entry — append-only, like the other llore docs. Include:
- Audience reception (what landed, what fell flat)
- Whether anyone followed up on the funding offer
- Questions asked (informs slide 10 evolution next time)
- Any commitments made

- [ ] **Step 2: Use daia to draft if useful**

```bash
daia --system 'Draft a llore-style recap entry for a leadership presentation
that was just delivered. Tone: matter-of-fact, present tense (entries become
past tense naturally), capture reasoning not just facts.' \
  '<paste rough notes / impressions here>' \
  > llore/11_2026-05-21-leadership-presentation-recap.md
```

- [ ] **Step 3: Commit**

```bash
git add llore/11_2026-05-21-leadership-presentation-recap.md
git commit -m "docs(llore): recap 2026-05-21 leadership presentation"
```

---

## Self-review (writing-plans skill checklist)

**Spec coverage:**
- §1 Goals → covered by overall plan structure
- §2 Framing (Approach C) → embedded in Tasks 5-6 speaker notes drafting prompts
- §3 Slide outline (10 slides) → Tasks 5, 6, 9
- §4 Demo segment → Tasks 4 (screenshots), 10 (recording), 11 (rehearsal), 14 (dry-run)
- §5 Stewardship + soft ask → Tasks 6 (slide 8 wording), 8 (pricing verification)
- §6 Prep schedule → Phase 1 / 2 / 3 structure
- §7 Daia leverage table → Tasks 2 (subagent), 3 (batch+synthesis), 5-7 (daia drafts), 8 (`daia-draft-subject`)
- §8 Risk register → Tasks 10 (recording fallback), 13 (offline-capable), 11 (rehearsal phrasing)
- §9 Open items → Tasks 2, 8, 12 cover each
- §10 Out of scope → respected (no production rollout, no Hot Tickets plan, no M4)
- §11 Success criteria → not directly testable, but Task 15 captures whether they were met

**Placeholder scan:** All commands have concrete arguments; all daia prompts are written out; no "TBD / TODO / fill in later" remain except where intentionally deferred to Ray's choice (slide tool, recording tool, `$STAFF_ADMIN_PASSWORD`) which are noted explicitly.

**Type / name consistency:** `docs/presentation/2026-05-21/` path used consistently. File names match across tasks (`speaker-notes.md`, `bc-comparison-research.md`, `llore-synthesis.md`, `since-april-demo.md`, `rehearsal-notes.md`, `demo-recording.mp4`, screenshot names). `demo-preflight.sh` / `demo-teardown.sh` referenced verbatim per `DEMO.md`. Daia model names match the skill's calibration table.
