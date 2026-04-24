# Demo Walkthrough Script — 2026-04-24

Written to be read aloud (~5 min) or paraphrased. Stage directions are in
`[brackets]`. Target length is deliberately short so the demo breathes
and there's room for questions at the end.

**Audience:** Ray's manager + the Materials Selection & Acquisition Manager.
Both already know Datasette.

---

## 1. Setup (30s)

> "Thanks for taking a look. What you're about to see is a small Datasette
> plugin we've been building that lets patrons suggest books for the library
> to purchase, and a background bot that does a first pass on each request
> before it lands in the selector's queue.
>
> The goal isn't to automate selection — selectors still make every call.
> The goal is to take the clerical layer off their plate: the ISBN
> lookups, the 'do we already own this,' the 'what book did they actually
> mean.' The bot does that up front, so what the selector sees is already
> resolved."

`[Switch to the laptop. Tailnet URL is in the browser already, or cmd+L and
paste from DEMO.md if needed.]`

---

## 2. Patron view (60s)

> "First, what a patron sees. This is the public submission page — they
> log in with their library card and PIN, same as any other patron service.
> I'll log in as a test patron."

`[Log in: 12345678901234 / 1234]`

> "This is the whole patron surface — one field. They paste in whatever
> they have: a title, an ISBN, a link from Amazon, a scribbled half-memory.
> It's deliberately forgiving, because we want patrons to actually submit
> requests, not fight a form."

`[Submit a live request — anything. "The Power Broker by Robert Caro" works.
Land on the confirmation page.]`

> "And they get a confirmation. If they come back later" —

`[Click "My Requests"]`

> — "they can see every request they've submitted, along with status. So
> there's a loop back to the patron; they're not just shouting into the
> void."

`[Note the row you just submitted and the 5 pre-seeded ones. Don't dwell.]`

---

## 3. Staff view — the main event (3 min)

> "Now let me switch to the staff side. This is where selectors live."

`[Log out as patron. Log in as staff: admin / admin. Navigate to the
purchase_requests table.]`

> "This is a standard Datasette table view — I know you both know Datasette,
> so I won't belabor that. What I want to point at are the bot fields: the
> catalog_match column, the openlibrary_enrichment_json, bot_notes. Every
> request gets processed before it reaches this view.
>
> Let me walk through a few representative ones. These are real-looking
> patron inputs, each picked to show one capability."

`[Open demo:01-yellowface]`

> "Request one. Patron wrote, 'Yellowface by R.F. Kuang, ISBN 9780063250833,
> saw a great review.' The bot pulled the ISBN out of the free text,
> checked our catalog — we don't own it — then queried Open Library and
> pulled the real title, the author, publish year, subjects. Selector
> opens this row and doesn't have to look up a single thing. They just
> decide: do we want it, yes or no."

`[Open demo:02-freetext]`

> "Request two is more honest about where we are today. Patron wrote,
> 'looking for that new book about AI by the guy from Google, blue cover,
> I think it came out last year.' No identifier, no clean title. The bot
> extracts what it can — basically nothing actionable — and this one falls
> to the selector to resolve the old-fashioned way. The next thing we'll
> be working on, Milestone 4, is exactly this: using an LLM to normalize
> messy input. That's not in today's demo. I'm flagging it because this is
> the single biggest gap we know about."

`[Open demo:03-thewomen]`

> "Request three. Patron asked for 'The Women by Kristin Hannah, ISBN
> 9780312577230.' Bot extracted the ISBN, checked the catalog — and we
> already own it. Duplicate caught before it ever reached the selector's
> queue. This is a win we get on day one: we stop spending selector time
> on things that shouldn't have made it this far."

`[Open demo:04-doi]`

> "Request four — a scholarly article with a DOI. Just showing this one
> because the extraction handles DOIs as well as ISBNs. So this isn't
> only a book tool; journal articles and individual chapters get the same
> treatment."

`[Open demo:05-amazon-url]`

> "And request five. Patron didn't write anything — they just pasted an
> Amazon link. The bot pulled the ISBN out of the URL, checked our
> catalog, then enriched from Open Library. Came back as 'James' by
> Percival Everett. That's the kind of thing you couldn't do with a form
> that required structured fields; you'd make the patron do that
> extraction. Here they don't."

`[Go back to the table. Pick demo:03-thewomen. Click into it and change
status to in_review.]`

> "And of course this is just a Datasette table — I can move status in
> place. Let me mark that one in review."

`[Change status. Save. Then navigate to request_events for the same row.]`

> "Which brings me to the last thing I want to show — the audit trail.
> Every status change, every bot run, every login attempt is logged here.
> So there's no ambiguity about who did what, and if the bot misbehaves
> we can see exactly what it did."

---

## 4. What's next (30s)

> "To close: three things we're working on next.
>
> **One,** the LLM input refinement I mentioned — for requests like #2
> that currently fall through the bot. We have a design for this;
> implementation is the next milestone.
>
> **Two,** consortium checking. Before we spend money, check OhioLINK and
> SearchOHIO. That's waiting on their API access.
>
> **Three,** selection guidance — the bot drafting a short staff-facing
> note: 'fits the YA fiction budget, three consortium libraries own it,
> here's the book's critical reception.' Selector still decides, but they
> have a starting point.
>
> Happy to take questions, or show you any piece of this in more detail."

`[Stop talking. Let silence happen. Do not fill it.]`

---

## Quick reference while speaking

- **Patron creds:** `12345678901234 / 1234`
- **Staff creds:** `admin / admin`
- **If anything breaks:** see `DEMO.md` → Fallbacks
- **If you lose your thread:** you're on the staff table view, walking through the 5 demo requests in order
