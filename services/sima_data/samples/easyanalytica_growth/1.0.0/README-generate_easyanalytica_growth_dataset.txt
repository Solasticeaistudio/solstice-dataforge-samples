EasyAnalytica Growth Dataset Engine
==================================

Purpose
-------
This generator creates a dashboard-ready SaaS growth dataset pack that can be imported directly into EasyAnalytica with minimal setup. The design goal is:

- Immediate dashboard value
- Zero cleanup joins
- Realistic SaaS growth behavior
- Base facts plus derived metrics

Output Files
------------
The generator writes a relational CSV pack:

- companies.csv
- growth_metrics.csv
- channel_performance.csv
- customer_segments.csv
- metric_definitions.csv
- dashboard_suggestions.csv

Default Output Directory
------------------------
services\sima_data\datasets\easyanalytica_growth\1.0.0

How To Run
----------
From the repository root:

python "services\sima_data\engines\dataset_engines\generate_easyanalytica_growth_dataset.py"

Custom example:

python "services\sima_data\engines\dataset_engines\generate_easyanalytica_growth_dataset.py" --companies 20 --start-date 2024-01-01 --end-date 2025-12-31 --seed 7

Import Order
------------
Recommended order in EasyAnalytica:

1. companies.csv
2. growth_metrics.csv
3. channel_performance.csv
4. customer_segments.csv
5. metric_definitions.csv
6. dashboard_suggestions.csv

Recommended Joins
-----------------
- companies.company_id -> growth_metrics.company_id
- companies.company_id -> channel_performance.company_id
- companies.company_id -> customer_segments.company_id

Design Principles
-----------------
1. One clear grain per table
- growth_metrics: one row per date x company
- channel_performance: one row per date x company x channel
- customer_segments: one row per company x segment

2. Base facts plus derived metrics
- Base facts: revenue, new_customers, churned_customers, active_customers, marketing_spend, impressions, clicks, conversions, cost
- Derived metrics: mrr, cac, ltv, churn_rate, conversion_rate, click_through_rate

3. Scenario realism
The engine generates a mix of SaaS company profiles:
- steady_plg
- paid_accelerator
- enterprise_lumpy
- seasonal_b2c
- churn_recovery
- capital_infusion

This helps dashboards look credible instead of random.

Suggested Dashboards
--------------------
Use dashboard_suggestions.csv as a starter for:

- SaaS Growth Overview
- Acquisition Efficiency
- Customer Health
- Segment Economics

Suggested first charts:
- Revenue Over Time
- MRR and Active Customers
- CAC vs LTV
- Channel Revenue Contribution
- New vs Churned Customers
- Segment LTV/CAC

Why This Pack Works Well For EasyAnalytica
------------------------------------------
- Clean foreign keys
- No ambiguous table grain
- Time-series ready
- Derived metrics already included
- Relationships are obvious and stable

Notes
-----
- Dates are ISO-8601.
- Currency is assumed to be USD.
- No null-heavy columns are introduced unless needed.
- The random seed is configurable for reproducibility.

Related Documentation
---------------------
See:

- services\sima_data\engines\dataset_engines\SCHEMA_easyanalytica_growth_dataset.md
