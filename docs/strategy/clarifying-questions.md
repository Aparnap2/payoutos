# PayoutOS — Clarifying Questions & Frozen Phase 1 Decisions

**Status:** Frozen as Phase 1 starting assumptions (2026-12-28)  
**Unresolved dependencies:**
1. Domain (`payoutos.com`?), GitHub org/repo URL, and contact/booking link — do not hardcode until owned.
2. Access to real, redacted Amazon India Settlement + Bank CSV exports for parser validation.
3. Access to one experienced Amazon India marketplace accountant/bookkeeper for taxonomy & pilot review.

---

## Frozen Decision Snapshot

| Area | Decision |
| :--- | :--- |
| Founder advantage | Technical execution (agents, RAG, integrations, automation) |
| Primary acquisition | Partner / white-label for accounting & bookkeeping firms |
| Secondary acquisition | Direct to Amazon India sellers |
| Domain expert | Recruit one (not confirmed yet) |
| Pricing visibility | Show indicative INR ranges **only** on Historical Diagnostic / Partner pages |
| Brand / domain / links | Brand `PayoutOS`; domain, GitHub URL, and contact link `Not confirmed` |
| Initial target segment | Indian Amazon sellers, ₹20 lakh–₹2 crore/month online sales (no FBA-only narrowing yet) |
| Data source strategy | Documented Amazon V2 settlement format + synthetic fixtures first; real redacted files next |
| Build priority | **Option A — Core Engine first** (spec → schema → synthetic data → reconciliation → CLI → tests) |
| Website tech stack | Astro / static HTML-first site (built minimally alongside core engine) |
| MVP interface | CLI + HTML/Markdown report output only (no web UI until repeated real-user review needed) |
| Lead magnet delivery | Synthetic preview + local OSS CLI initially |
| AI / LLM in v0.1 | **Deterministic only** — zero external LLM calls by default |
| Geography / scope | India / Amazon India / INR only in Phase 1 (Shopify/Flipkart listed as planned next) |

---

## Reference Pricing Hypotheses (Validate Before Treating as Market Prices)

- Historical diagnostic: `₹5,000–₹15,000`
- Single-channel managed service: `₹10,000–₹30,000/month`
- Multi-channel managed service: `₹30,000–₹75,000+/month`
