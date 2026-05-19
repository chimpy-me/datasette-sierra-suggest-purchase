# llore/ design-doc synthesis

> **Daia-routed output — verify before quoting on a slide.** Produced via `daia-batch` over `llore/` + a synthesis call with `gpt-oss:20b` on 2026-05-19. The local model paraphrases and occasionally hallucinates specific symbol names or endpoints — e.g., the "Sierra login endpoint" below is paraphrased; the real auth endpoint is `/iii/sierra-api/v6/patrons/auth`. Some "decisions" reflect historical states from earlier llore docs (e.g., the 2-day POC scope), not current project state. Treat this file as **Q&A backup material**, not authoritative wording. Spot-check against `llore/04_suggest-a-bot-design.md` and the current `CLAUDE.md` before quoting.

---

## What the project decided and why (slide 10 appendix material)

- **Single‑click Sierra login via `/iii/sierra-api/login`** – keeps UX minimal, aligns with existing auth‑plugin, and removes token‑caching complexity.  
- **Local SQLite view for patron attributes** – faster login checks, eliminates REST latency, satisfies rate‑limit verification without repeated external calls.  
- **Patron cookie contains only Sierra record ID** – eliminates PII storage, preserves a clean security boundary, and lets staff fetch full data on demand.  
- **Rate limiting OFF for 2‑day demo, enabled in Phase 1** – removes accidental caps during rapid iteration while planning for future control.  
- **Single dedicated Datasette instance for patron + staff paths** – avoids cookie conflict, simplifies CSRF handling, and eases deployment.  

## Capability moments worth surfacing in Q&A

- **Evidence‑first request handling** – deterministic ISBN/ISSN/DOI extraction is persisted, ensuring a clean payload for downstream scoring and audit.  
- **Catalog deduplication with smart‑bar parsing** – raw catalog lines are stored; parsing occurs in Phase 2, preventing "black‑box" decisions now while keeping auditability.  
- **LLM‑assisted hint extraction** – a local `llama3.1:8b` model with tool‑calling offers rapid, offline, function‑call scoring, avoiding cloud latency and costs.

## Open items / stale decisions worth flagging before the talk

- **Debate on REST vs SQLite view for all patron data** – latency versus freshness trade‑off remains untested for high‑traffic scenarios.  
- **Choice of license** – currently under discussion between Apache‑2.0 vs a source‑available non‑commercial license to balance openness and commercial control.  
- **Retention policy configuration** – 1‑year and 3‑year defaults are provisional; stakeholders must approve final retention windows.
