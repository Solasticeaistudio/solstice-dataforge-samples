# BI Vendor Outreach — EasyAnalytica Growth Pack

Templates for reaching out to BI / analytics vendors. Lead with the "first-import friction" pain; end with the sample as a lead magnet.

**Targets (in rough order of fit):**

1. Hex
2. Count.co
3. Preset (Apache Superset)
4. Evidence.dev
5. Metabase
6. Omni Analytics
7. Lightdash
8. Mode (Sigma-owned)
9. Sigma Computing
10. Deepnote

---

## Template A — Short cold email (best for founders / heads of product)

**Subject:** Sample data for first-import demos

Hi [first name],

One of the quietest drop-off points for BI tools is the first 10 minutes of onboarding — users without clean data stare at an empty canvas and bounce.

I build synthetic SaaS growth datasets designed to fix exactly that moment. Each pack imports into [vendor] in one shot and produces a credible dashboard without any joins, modeling, or cleanup.

Attached is a 6-company, 90-day sample (6 CSVs, ~82KB) including pre-calculated MRR / CAC / LTV / churn, 7 marketing channels, segment economics, and starter dashboard recipes.

If it's useful as onboarding data or a demo template, I can customize the full pack (scale, date range, industry mix, growth profiles) for your product. Happy to license per-customer or white-label.

Worth a 15-min chat?

Best,
[name]

---

## Template B — LinkedIn message (shorter)

Hi [first name] — I make synthetic SaaS metrics datasets designed for BI-tool onboarding flows. Sending you a free 6-company sample in case it's useful as [vendor]'s first-import demo data. No pitch — just want your honest read on whether it solves the empty-canvas problem.

---

## Template C — Warm intro / customer success angle

**Subject:** Demo dataset for your onboarding flow

Hi [first name],

I noticed [vendor] ships sample datasets with the product ([specific observation, e.g., "the taxi trips demo," "the Stripe-style sample"]). Curious whether you've ever wanted a SaaS-metrics-native pack — pre-calculated MRR/CAC/LTV, realistic growth narratives, clean joins.

I built one. 6 CSVs, imports clean, dashboards populate instantly. Attaching the sample — let me know if you'd want to bundle a licensed version, or if it'd be useful to your SEs/onboarding team.

Best,
[name]

---

## Template D — "We solve the empty dashboard problem" (product-marketing angle)

**Subject:** What your new users see in the first 10 minutes

Hi [first name],

Most analytics products have the same drop-off pattern: users connect their own data → see weird nulls, inconsistent joins, unclear metric definitions → bounce before getting to insight.

A clean sample dataset flips that. The EasyAnalytica Growth Pack is purpose-built for BI onboarding: 6 CSVs, pre-calculated SaaS metrics, realistic growth narratives, zero cleanup. Drop it into [vendor] and a new user can build a real dashboard in 10 minutes.

Sending the sample in case it's useful for:
- your onboarding / first-value flow
- SE demos
- template galleries
- tutorial content

Happy to white-label or license. Under $5K for a bundled onboarding pack, or custom pricing for larger scale.

Best,
[name]

---

## Talking points for any call

**Why this data is different:**
- Purpose-built for BI imports (stable IDs, clean joins, no null-heavy columns)
- Pre-calculated SaaS metrics (MRR, CAC, LTV, churn, conversion, CTR)
- 6 distinct growth narratives so dashboards show realistic variance
- Cross-table consistency: daily channel conversions sum to new_customers exactly
- Self-documenting via `metric_definitions.csv` + `dashboard_suggestions.csv`

**Commercial options:**
- **Onboarding license** — $3K–$8K one-time for a specific persona/template pack, white-labeled
- **Template gallery** — $8K–$20K for 3–5 industry variants (SaaS, E-comm, FinTech, etc.)
- **Custom generation** — $15K–$40K for scale + custom profiles + ongoing regeneration
- **Sample + upsell** — free sample ships with your product, paid full pack available behind a gate

**Avoid leading with price.** Lead with the problem (empty-canvas onboarding drop-off) and let them ask.

---

## Follow-up cadence

1. **Day 0** — send Template A or D with sample attached
2. **Day 4** — short bump: "Did the sample land? Happy to walk through it."
3. **Day 10** — value-add: share a screenshot of the sample running in *their* product if you can build one
4. **Day 21** — final: "Parking this for now — if it ever becomes relevant, the sample is yours to use."

Don't flood. BI-vendor PMs get pitched heavily; 3–4 touches max.

---

## Public distribution (parallel motion)

- **Hugging Face Datasets** — upload sample with this README, tag `tabular`, `saas`, `analytics`, `dashboards`
- **Kaggle** — upload as "EasyAnalytica Startup Growth Pack (Sample)"
- **GitHub** — public repo with sample + generator stub (production generator gated)
- **Reddit** — r/analytics, r/BusinessIntelligence, r/SaaS as "free resource" posts
- **Show HN** — "Show HN: A synthetic SaaS metrics dataset built for BI dashboards"

Each public channel is a lead-gen funnel to the paid pack. Keep the sample permissive; gate the full pack.
