# Anthropic Claude pricing — verification for slide 8

> Verified 2026-05-19 via WebFetch on `claude.com/pricing` (redirected from `anthropic.com/pricing`). The ~$100/mo anchor in the design spec is confirmed by the Claude Team Premium seat tier. Re-verify Wednesday before the deck finalizes in case Anthropic adjusts pricing.

## Tier summary

### Pro (individual)
- **Price:** $17/mo billed annually ($200 up front), $20/mo billed monthly
- Not relevant for the slide 8 ask (individual tier).

### Max (individual)
- **Price:** From $100/mo
- Two usage levels: 5× or 20× Pro usage
- Monthly or annual subscription
- Individual tier — possible fit if Ray stays the sole user.

### Team (organizational)
- **Standard seat:** $20/seat/mo billed annually ($25 monthly)
- **Premium seat:** $100/seat/mo billed annually ($125 monthly) ← **matches the slide 8 anchor**
- Mix-and-match seat types
- Central billing and administration
- 5–150 person teams
- Includes Enterprise search, SSO, admin controls, Claude Code, Claude Cowork, no model training on content by default
- This is the right tier for a CHPL line item.

### Enterprise
- $20/seat + usage at API rates
- **Annual invoicing; supports ACH and net terms**
- **Supports MSA, PO, and non-standard terms** ← directly addresses fiscal's "no credit card / PO-friendly" requirement
- Self-serve and sales-assisted paths
- Tiered incentives on committed spend
- Includes role-based access, SCIM, audit logs, compliance API, custom data retention, HIPAA-ready, Claude Security (beta)

### Education Plan
- Plan structure exists for institutions
- Specific pricing not detailed publicly

## What this means for slide 8

**Slide 8 anchor remains: "~$100/mo, annual invoice, no credit card."**

The right tier to name in the offline conversation is **Claude Team — Premium seat — $100/seat/mo billed annually**. The premium tier is appropriate for Ray's actual usage shape; standard ($20/seat) would not provide enough headroom.

For the explicit fiscal-friendly requirements (no credit card, PO-friendly, annual billing): the **Enterprise** tier explicitly supports PO, MSA, ACH, and net terms. If CHPL fiscal pushes back that even the Team plan doesn't fit their billing model, **Enterprise** is the fallback path — and Anthropic appears willing to sell at a small seat count through it.

## Open follow-ups for the offline funding conversation

1. Confirm whether Team Premium (5+ seat minimum, even if only 1 is actively used) is workable, vs. Enterprise.
2. Ask Anthropic sales about minimum seat counts and PO acceptance directly.
3. Get a single-page quote in writing that fiscal can budget against.
4. Decide whether to start at Team Standard ($20) and upgrade if usage demands, or start at Premium.
