# Solstice SaaS Growth Pack

A dashboard-ready synthetic SaaS metrics package for BI demos, RevOps analytics, product onboarding, and SaaS growth workflow testing.

## Contents

- `tables/companies.csv`
- `tables/growth_metrics.csv`
- `tables/channel_performance.csv`
- `tables/customer_segments.csv`
- `tables/metric_definitions.csv`
- `tables/dashboard_suggestions.csv`

## Generation Config

- Companies: 3
- Date range: 2024-01-01 to 2024-01-14
- Seed: 7
- Synthetic data only: no real company, customer, or personal data

## Join Keys

- `companies.company_id = growth_metrics.company_id`
- `companies.company_id = channel_performance.company_id`
- `companies.company_id = customer_segments.company_id`
