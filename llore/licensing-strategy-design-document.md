# Licensing Strategy Design Document (Open Source vs Source-Available)  
*Version:* 0.1 (Draft)  
*Date:* 2026-01-24  
*Audience:* Project maintainer(s), potential contributors, prospective adopters, commercial partners  
*Purpose:* Provide a practical, decision-oriented overview of licensing models and complementary controls (e.g., trademark) to support: (a) broad community use, (b) an “official paid support” offering, and (c) some protection against commercial free‑riding.

---

## 1. Problem Statement

You want to publish code publicly so that individuals and mission-driven organizations (e.g., libraries, nonprofits, civic tech) can **download, modify, and use** it broadly. You also want the option to offer **paid support** and would prefer to **discourage or prevent third parties from monetizing support** around the same code—especially by leveraging your reputation and brand.

This document lays out the available models and the core trade-offs, including what is and is not feasible to control through licensing alone.

---

## 2. Key Concepts and Constraints

### 2.1 “Open Source” vs “Source-Available”
- **OSI Open Source (Open Source Definition / OSD):** licenses must **not** restrict commercial use or discriminate by field of endeavor. If you require “noncommercial only,” you are **not** OSI open source.
- **Source-Available:** code is visible and modifiable, but use is restricted (commonly: noncommercial restrictions, hosting restrictions, or time-delayed open sourcing). Often more monetizable, but less adoptable and less compatible with “open source” ecosystems.

### 2.2 Support is Typically Not Licensable in the Way You Want
Even with strong copyleft licenses, it is difficult to stop someone from offering:
- paid hosting
- paid consulting/support
- paid training
…because these are services, not necessarily distributions of derivative software.

Therefore, if your concern is “others selling *support*,” the most effective control is usually **trademark and branding**, not license terms.

### 2.3 Trademarks and “Official” Status
You can often prevent others from claiming:
- “Official support”
- “Certified partner”
- use of your logo / marks
…unless they have permission. This allows a real “official support” business while keeping software open source.

---

## 3. Design Goals and Non‑Goals

### 3.1 Goals
1. Enable broad, low-friction adoption among libraries and community users.
2. Create a viable path for **paid official support** and services.
3. Reduce brand-based free-riding (confusion about what is “official”).
4. Keep the legal/compliance overhead manageable.

### 3.2 Non‑Goals (or “Hard/Expensive Goals”)
1. Perfectly preventing any commercial entity from benefiting from the software.
2. Preventing all third-party paid support offerings via license terms.
3. Avoiding any ambiguity around “commercial use” without legal review.

---

## 4. Option Set

### Option A — OSI Open Source + Trademark Policy (Recommended for Adoption)
**What it is:** Use an OSI license (Apache-2.0/MIT/GPL/AGPL, etc.) and pair it with a **Trademark Policy** that controls who can market “official” support and use the project name/logo in commerce.

**What it achieves**
- High adoption potential (compatible with procurement and open-source norms).
- Allows third parties to offer support, but limits them from presenting it as **official**.
- Makes your “Official Support” offering credible and protectable.

**Limitations**
- You cannot generally stop competitors from offering paid support.
- Success depends on you actually maintaining a brand presence and enforcing policy when necessary.

**Best when**
- You want wide community uptake and ecosystem compatibility.
- You are comfortable competing on service quality and brand reputation.

**Sub-choices**
- *Permissive license (Apache-2.0 or MIT):* easiest adoption, easiest for vendors to embed/resell.
- *Copyleft license (GPL/AGPL):* increases leverage against proprietary embedding and (with AGPL) hosted modifications, but still does not reliably stop “paid support.”

---

### Option B — Dual Licensing (Open Source + Commercial License)
**What it is:** Publish under a strong copyleft license (often GPL/AGPL) and sell an alternative proprietary/commercial license to organizations that want to embed it without copyleft obligations.

**What it achieves**
- Strong leverage for companies that want to keep downstream work closed.
- Clear monetization path beyond support.

**Limitations**
- Typically requires you to own (or have rights to relicense) all contributions:
  - Contributor License Agreement (CLA), or
  - copyright assignment, or
  - strict “no external code without assignment” policy.
- Does not cleanly prevent third-party support services.
- Can create contributor friction.

**Best when**
- You anticipate meaningful vendor embedding/redistribution and want a paid licensing path.

---

### Option C — Source-Available Noncommercial License + Paid Commercial License (Closest to “Nonprofit Free”)
**What it is:** Publish under a **noncommercial** license so community/nonprofit usage is free (as defined), but commercial use requires a paid commercial license.

**What it achieves**
- Closest match to “people can use it, but not make money from it without paying me.”
- Can reduce vendor monetization without permission.

**Limitations**
- Not OSI open source; many organizations will not adopt it.
- “Noncommercial” is hard to define and can create edge-case disputes:
  - Government contractors
  - Cost recovery and membership fees
  - Managed service providers
  - Public/private partnerships
- Potentially reduces community contributions and ecosystem integration.

**Best when**
- Your priority is monetization control over adoption velocity.

**Common implementation**
- “Noncommercial” public license + separate, negotiated commercial license (fees/SKUs).

---

### Option D — Business Source License (BSL) / Time-Delayed Open Source
**What it is:** Source-available now, with a **Change Date** where it becomes OSI open source later. You may also define “Additional Use Grant” permissions.

**What it achieves**
- Protects commercialization early while preserving a pathway to open source.
- Can be attractive if you want to start “protected” and later become open source.

**Limitations**
- Not open source before the change date.
- Still requires careful definition of what is allowed during the protected window.
- Adds administrative overhead (versioning, change dates, policy).
- Might confuse adopters unless messaging is crisp.

**Best when**
- You want a runway for sustainability but ultimately want OSI open source.

---

### Option E — “Anti-Cloud” / Service-Protection Licenses (SSPL-like)
**What it is:** Licenses designed to prevent cloud providers from offering your project as a service without open-sourcing their service stack.

**What it achieves**
- Targets a specific class of free-riding (SaaS hosting at scale).

**Limitations**
- Typically not OSI open source.
- May be controversial and rejected by many organizations.
- Less relevant if your primary concern is traditional vendor support/consulting.

**Best when**
- Your largest threat model is “large SaaS provider monetizes hosting” rather than consulting.

---

## 5. Decision Framework

### 5.1 Quick Decision Tree
1. Do you require OSI open source for adoption and ecosystem compatibility?
   - **Yes** → Option A (plus trademark), optionally with copyleft (AGPL/GPL).
   - **No** → Continue.
2. Do you want to restrict commercial usage outright (paid license required for commercial use)?
   - **Yes** → Option C (noncommercial source-available) or Option D (BSL).
   - **No** → Option A or B.
3. Do you want a path to monetize via licensing (not just support)?
   - **Yes** → Option B (dual licensing) or Option C/D (source-available licensing).
   - **No** → Option A (open source + trademark + services).

### 5.2 Adoption vs Control Matrix
| Model | OSI Open Source | Adoption Potential | Vendor Monetization Control | Complexity | Notes |
|---|---:|---:|---:|---:|---|
| A: OSI + Trademark | Yes | High | Medium (brand control) | Low–Med | Best default for community + services |
| B: Dual License | Partially (one side) | Medium–High | Medium–High (embedding) | High | Needs CLA/ownership discipline |
| C: Noncommercial | No | Low–Medium | High | Medium | Closest to “nonprofit free” |
| D: BSL | Later | Medium | Medium–High (early) | Medium–High | “Protected then open” |
| E: Anti-cloud | No | Low–Medium | Medium (SaaS-specific) | Medium | Controversial; niche fit |

---

## 6. Practical Recommendation (Most Likely to Work Well)

### Recommended Baseline: OSI License + Trademark Policy + “Official Support” Program
If your core product-market fit is with libraries and other mission-driven organizations, and you want maximal adoption and community trust:

1. Pick an OSI license:
   - **Apache-2.0** if you want broad reuse and minimal friction.
   - **AGPLv3** if you want leverage against proprietary hosted modifications and SaaS-style free-riding.
2. Add a **Trademark Policy** that clearly defines:
   - what constitutes “official” support
   - what names/logos are protected
   - acceptable nominative use (“support for X”) vs prohibited (“official X support”)
3. Offer a concrete support product:
   - SLA tiers (response times, escalation)
   - roadmap influence / sponsor benefits
   - training and onboarding packages
4. Optional: create a **Certified Partner** program where third parties can sell services **with permission** and brand association (for a fee).

This is the most common, durable strategy for “open source + paid support” businesses.

---

## 7. Implementation Components (What You Actually Publish)

### 7.1 License File
- `LICENSE` containing your chosen license text.
- `NOTICE` if using Apache-2.0 (as applicable).

### 7.2 Trademark Policy
Add `TRADEMARKS.md` describing:
- ownership of marks (project name/logo)
- permitted uses (descriptive references)
- prohibited uses (implied endorsement, logo usage, “official” claims)
- partner program and how to obtain permission
- reporting and enforcement process

### 7.3 Support Offerings Document
Add `SUPPORT.md` describing:
- what “official support” includes
- support channels
- SLAs
- pricing model (or contact process)
- scope boundaries

### 7.4 Licensing FAQ
Add `LICENSING_FAQ.md` with scenarios:
- “Can my library use this in production?”
- “Can a vendor bundle this?”
- “Can I offer support?”
- “Can I host it as a managed service?”
- “Can I modify it and keep changes private?”
- “What counts as using the name/logo?”

---

## 8. Contributor and Governance Considerations

### 8.1 If you plan Dual Licensing later
Put governance in place early:
- CLA or copyright assignment process
- clear “inbound=outbound” contribution rule
- clean provenance tracking

### 8.2 If you plan Source-Available (Noncommercial/BSL)
- contributions may be lower; some contributors avoid non-OSI projects
- clarity in definitions is critical
- anticipate “license negotiations” and budget time for it

---

## 9. Risks and Mitigations

### Risk: “Noncommercial” ambiguity causes friction or disputes
- **Mitigation:** define terms precisely; provide examples; consider counsel review.

### Risk: Open source license enables competitors
- **Mitigation:** trademark policy + strong docs + excellent official support + partner program.

### Risk: Community distrust if license messaging is unclear
- **Mitigation:** be explicit: “open source” vs “source-available”; avoid ambiguous marketing.

### Risk: Enforcement burden
- **Mitigation:** focus enforcement on brand misuse (clearer, narrower), not general commercialization.

---

## 10. Suggested Next Steps

1. Choose your primary strategy:
   - **Default:** Option A (OSI + Trademark + Official Support)
   - If you truly require commercial restrictions: Option C or D
2. Draft initial policy files:
   - `TRADEMARKS.md`, `SUPPORT.md`, `LICENSING_FAQ.md`
3. Decide whether you want to allow third-party service providers via:
   - “Certified Partner” program (paid) OR
   - case-by-case permission grants
4. If dual licensing is on the table later:
   - adopt a CLA now and document contributor process in `CONTRIBUTING.md`

---

## Appendix A: Example “Official Support” SKUs (Illustrative)
- **Community (Free):** best-effort GitHub issues/discussions
- **Standard Support:** email support, 2 business day response, upgrade guidance
- **Priority Support:** 1 business day response, incident bridge option, security advisories
- **Implementation Package:** onboarding, configuration, integration consulting (fixed fee)
- **Training:** remote workshops, admin runbooks, documentation package

---

## Appendix B: Reference Links (URLs in a code block)
```text
Open Source Definition (OSI): https://opensource.org/osd
Google Open Source: Trademarks (overview): https://google.github.io/opencasebook/trademarks/
PolyForm Noncommercial license: https://polyformproject.org/licenses/noncommercial/1.0.0/
Commons Clause: https://commonsclause.com/
MariaDB Business Source License FAQ: https://mariadb.com/bsl-faq-mariadb/
OSI note on SSPL not being open source: https://opensource.org/blog/the-sspl-is-not-an-open-source-license
MySQL dual licensing overview: https://www.mysql.com/about/legal/licensing/oem/
```
