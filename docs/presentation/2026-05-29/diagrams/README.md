# Architecture diagrams — 2026-05-29 deck

Source is the `.svg` (editable text); the `.png` is a retina render (2x) for dropping
straight into the slide tool.

- **`architecture-slide3.svg/.png`** — Slide 3 ("What I built"). Minimal, leadership-
  facing: the 4-step flow (Patron → web app → suggest-a-bot → Staff) plus the two
  enrichment sources (Sierra catalog, Open Library metadata).
- **`architecture-slide8-appendix.svg/.png`** — Slide 8 (appendix / Q&A backup). Full
  wiring: web app (Datasette + plugin), the scheduled bot, the SQLite store +
  `request_events` audit, Sierra (auth + catalog), Open Library (the only external
  call), and a dashed **"Planned (off today)"** cluster for the config-gated
  consortium-check and LLM refinement/assessment stages.

## Fidelity notes (don't overclaim)

- Active bot stages today: **catalog lookup (Sierra)** + **Open Library enrichment**.
- `consortium_check` and `input_refinement` (LLM) are **config-gated off** — shown only
  in the dashed "planned" cluster on the appendix diagram, never on slide 3.
- Open Library is the **only** external dependency; everything else is CHPL-owned.

## Re-render (SVG → PNG)

No rsvg/inkscape on this host; render through the cached Chromium via Playwright:

```python
# .venv/bin/python - <<'PY'   (run from repo root)
from playwright.sync_api import sync_playwright
import pathlib
CHROME = str(pathlib.Path.home() / ".cache/ms-playwright/chromium-1208/chrome-linux64/chrome")
d = pathlib.Path("docs/presentation/2026-05-29/diagrams")
specs = [("architecture-slide3.svg",1080,360),("architecture-slide8-appendix.svg",1120,620)]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
    for name,w,h in specs:
        c = b.new_context(viewport={"width":w,"height":h}, device_scale_factor=2)
        pg = c.new_page(); pg.goto((d/name).resolve().as_uri())
        pg.screenshot(path=str(d/name.replace(".svg",".png")), clip={"x":0,"y":0,"width":w,"height":h})
        c.close()
    b.close()
# PY
```
