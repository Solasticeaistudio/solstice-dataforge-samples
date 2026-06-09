import argparse
import csv
import math
import os
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta


CHANNELS = [
    "SEO",
    "Paid Search",
    "Content",
    "LinkedIn Ads",
    "Partnerships",
    "Outbound Sales",
    "Referral",
]

SEGMENTS = ["SMB", "Mid-Market", "Enterprise"]

INDUSTRIES = [
    "Developer Tools",
    "FinTech",
    "HealthTech",
    "HR Tech",
    "Cybersecurity",
    "Vertical SaaS",
]

COMPANY_PROFILES = [
    {
        "name_prefix": "Alpha",
        "growth_style": "steady_plg",
        "industry": "Developer Tools",
        "base_mrr": 32000,
        "monthly_growth_rate": 0.045,
        "base_churn_rate": 0.018,
        "paid_intensity": 0.18,
    },
    {
        "name_prefix": "North",
        "growth_style": "paid_accelerator",
        "industry": "FinTech",
        "base_mrr": 58000,
        "monthly_growth_rate": 0.062,
        "base_churn_rate": 0.024,
        "paid_intensity": 0.42,
    },
    {
        "name_prefix": "Bright",
        "growth_style": "enterprise_lumpy",
        "industry": "Cybersecurity",
        "base_mrr": 79000,
        "monthly_growth_rate": 0.037,
        "base_churn_rate": 0.012,
        "paid_intensity": 0.14,
    },
    {
        "name_prefix": "Clear",
        "growth_style": "seasonal_b2c",
        "industry": "HealthTech",
        "base_mrr": 41000,
        "monthly_growth_rate": 0.051,
        "base_churn_rate": 0.027,
        "paid_intensity": 0.28,
    },
    {
        "name_prefix": "Vector",
        "growth_style": "churn_recovery",
        "industry": "HR Tech",
        "base_mrr": 35000,
        "monthly_growth_rate": 0.033,
        "base_churn_rate": 0.036,
        "paid_intensity": 0.24,
    },
    {
        "name_prefix": "Summit",
        "growth_style": "capital_infusion",
        "industry": "Vertical SaaS",
        "base_mrr": 52000,
        "monthly_growth_rate": 0.055,
        "base_churn_rate": 0.021,
        "paid_intensity": 0.31,
    },
]

COMPANY_SUFFIXES = [
    "Tech",
    "Flow",
    "Analytics",
    "Scale",
    "Cloud",
    "Labs",
    "Core",
    "Loop",
    "Ops",
    "Stack",
]


@dataclass
class CompanyModel:
    company_id: str
    company_name: str
    industry: str
    growth_style: str
    founded_date: date
    starting_mrr: float
    monthly_growth_rate: float
    base_churn_rate: float
    paid_intensity: float
    avg_revenue_per_customer: float
    gross_margin_pct: float
    initial_active_customers: int


def daterange(start_date: date, end_date: date):
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def month_index_for(day: date, start_day: date) -> int:
    return (day.year - start_day.year) * 12 + (day.month - start_day.month)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def write_csv(path: str, fieldnames, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def choose_channel_weights(profile_name: str):
    base = {
        "SEO": 0.17,
        "Paid Search": 0.18,
        "Content": 0.13,
        "LinkedIn Ads": 0.11,
        "Partnerships": 0.12,
        "Outbound Sales": 0.16,
        "Referral": 0.13,
    }
    if profile_name == "steady_plg":
        base["SEO"] += 0.08
        base["Content"] += 0.07
        base["Referral"] += 0.05
        base["Paid Search"] -= 0.08
        base["Outbound Sales"] -= 0.05
    elif profile_name == "paid_accelerator":
        base["Paid Search"] += 0.16
        base["LinkedIn Ads"] += 0.08
        base["SEO"] -= 0.05
        base["Referral"] -= 0.04
    elif profile_name == "enterprise_lumpy":
        base["Outbound Sales"] += 0.12
        base["Partnerships"] += 0.08
        base["SEO"] -= 0.05
        base["Content"] -= 0.03
    elif profile_name == "seasonal_b2c":
        base["Paid Search"] += 0.07
        base["SEO"] += 0.05
        base["Referral"] += 0.05
    elif profile_name == "churn_recovery":
        base["Content"] += 0.05
        base["Referral"] += 0.05
        base["Outbound Sales"] -= 0.04
    elif profile_name == "capital_infusion":
        base["Paid Search"] += 0.09
        base["LinkedIn Ads"] += 0.06
        base["Partnerships"] += 0.03
        base["Referral"] -= 0.05

    total = sum(base.values())
    return {channel: weight / total for channel, weight in base.items()}


def build_companies(count: int, start_date: date, rnd: random.Random):
    companies = []
    rows = []
    for idx in range(count):
        profile = COMPANY_PROFILES[idx % len(COMPANY_PROFILES)]
        company_id = f"C{idx + 1:03d}"
        company_name = f"{profile['name_prefix']}{rnd.choice(COMPANY_SUFFIXES)}"
        founded_offset_days = rnd.randint(300, 2200)
        founded_date = start_date - timedelta(days=founded_offset_days)
        avg_rev = rnd.randint(180, 780)
        gross_margin = round(rnd.uniform(0.72, 0.91), 2)
        initial_active = max(80, int(profile["base_mrr"] / avg_rev))
        company = CompanyModel(
            company_id=company_id,
            company_name=company_name,
            industry=profile["industry"],
            growth_style=profile["growth_style"],
            founded_date=founded_date,
            starting_mrr=float(profile["base_mrr"]),
            monthly_growth_rate=profile["monthly_growth_rate"] * rnd.uniform(0.92, 1.08),
            base_churn_rate=profile["base_churn_rate"] * rnd.uniform(0.90, 1.12),
            paid_intensity=profile["paid_intensity"] * rnd.uniform(0.90, 1.10),
            avg_revenue_per_customer=float(avg_rev),
            gross_margin_pct=gross_margin,
            initial_active_customers=initial_active,
        )
        companies.append(company)
        rows.append(
            {
                "company_id": company.company_id,
                "company_name": company.company_name,
                "industry": company.industry,
                "growth_style": company.growth_style,
                "founded_date": company.founded_date.isoformat(),
                "avg_revenue_per_customer": f"{company.avg_revenue_per_customer:.2f}",
                "gross_margin_pct": f"{company.gross_margin_pct:.2f}",
                "initial_active_customers": company.initial_active_customers,
            }
        )
    return companies, rows


def monthly_seasonality(day: date, style: str):
    month_angle = (day.timetuple().tm_yday / 365.0) * 2 * math.pi
    if style == "seasonal_b2c":
        return 1.0 + 0.18 * math.sin(month_angle * 2)
    if style == "enterprise_lumpy":
        quarter_end = day.month in (3, 6, 9, 12)
        return 1.16 if quarter_end and day.day > 20 else 0.97
    if style == "capital_infusion":
        return 1.0 + 0.06 * math.sin(month_angle)
    return 1.0 + 0.03 * math.sin(month_angle)


def event_multiplier(day: date, style: str, start_date: date):
    month_no = month_index_for(day, start_date)
    if style == "churn_recovery":
        if 4 <= month_no <= 5:
            return 0.82
        if 6 <= month_no <= 8:
            return 1.10
    if style == "capital_infusion":
        if 7 <= month_no <= 10:
            return 1.22
    if style == "paid_accelerator":
        if month_no in (3, 4, 10):
            return 1.15
    return 1.0


def growth_multiplier(company: CompanyModel, day: date, start_date: date):
    month_no = month_index_for(day, start_date)
    baseline = (1.0 + company.monthly_growth_rate) ** (month_no / 12.0)
    return baseline * monthly_seasonality(day, company.growth_style) * event_multiplier(day, company.growth_style, start_date)


def allocate_channels(company: CompanyModel, day: date, total_new_customers: int, total_marketing_spend: float, rnd: random.Random):
    weights = choose_channel_weights(company.growth_style)
    rows = []
    remaining_customers = total_new_customers
    remaining_spend = total_marketing_spend
    conversion_pool = 0

    channel_names = list(weights.keys())
    for idx, channel in enumerate(channel_names):
        weight = weights[channel]
        if idx == len(channel_names) - 1:
            conversions = remaining_customers
            cost = remaining_spend
        else:
            conversions = int(round(total_new_customers * weight * rnd.uniform(0.90, 1.10)))
            conversions = max(0, min(remaining_customers, conversions))
            spend_weight = weight * (1.0 + (company.paid_intensity if channel in ("Paid Search", "LinkedIn Ads", "Outbound Sales") else -0.08))
            spend_weight = clamp(spend_weight, 0.02, 0.55)
            cost = round(total_marketing_spend * spend_weight, 2)
            cost = max(0.0, min(remaining_spend, cost))

        remaining_customers -= conversions
        remaining_spend = round(remaining_spend - cost, 2)

        channel_efficiency = 0.04 if channel in ("SEO", "Referral", "Content") else 0.025
        if channel == "Outbound Sales":
            channel_efficiency = 0.017
        impressions = max(0, int((conversions / max(channel_efficiency, 0.005)) * rnd.uniform(10, 22)))
        clicks = max(conversions, int(impressions * rnd.uniform(0.035, 0.14)))
        click_floor = conversions + rnd.randint(0, 25)
        clicks = max(click_floor, clicks)

        conversion_rate = conversions / clicks if clicks else 0.0
        if conversion_rate > 0.28:
            clicks = max(clicks, int(math.ceil(conversions / 0.28)))
        if impressions < clicks:
            impressions = clicks + rnd.randint(80, 600)

        revenue_generated = round(conversions * company.avg_revenue_per_customer * rnd.uniform(0.8, 1.25), 2)
        rows.append(
            {
                "date": day.isoformat(),
                "company_id": company.company_id,
                "company_name": company.company_name,
                "channel": channel,
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
                "cost": f"{cost:.2f}",
                "revenue_generated": f"{revenue_generated:.2f}",
                "conversion_rate": f"{(conversions / clicks) if clicks else 0.0:.4f}",
                "click_through_rate": f"{(clicks / impressions) if impressions else 0.0:.4f}",
            }
        )
        conversion_pool += conversions

    if rows and conversion_pool != total_new_customers:
        delta = total_new_customers - conversion_pool
        rows[-1]["conversions"] += delta
        rows[-1]["revenue_generated"] = f"{float(rows[-1]['revenue_generated']) + (delta * company.avg_revenue_per_customer):.2f}"
        rows[-1]["conversion_rate"] = f"{(rows[-1]['conversions'] / rows[-1]['clicks']) if rows[-1]['clicks'] else 0.0:.4f}"

    return rows


def build_customer_segments(companies, rnd: random.Random):
    rows = []
    segment_mix = {
        "SMB": {"rev_factor": 0.65, "churn_factor": 1.22, "cac_factor": 0.72},
        "Mid-Market": {"rev_factor": 1.0, "churn_factor": 1.0, "cac_factor": 1.0},
        "Enterprise": {"rev_factor": 2.4, "churn_factor": 0.58, "cac_factor": 2.6},
    }
    for company in companies:
        for segment in SEGMENTS:
            mix = segment_mix[segment]
            avg_revenue = round(company.avg_revenue_per_customer * mix["rev_factor"] * rnd.uniform(0.92, 1.08), 2)
            churn_rate = clamp(company.base_churn_rate * mix["churn_factor"] * rnd.uniform(0.90, 1.10), 0.004, 0.14)
            avg_cac = round((company.avg_revenue_per_customer * 0.75) * mix["cac_factor"] * rnd.uniform(0.9, 1.12), 2)
            avg_ltv = round((avg_revenue * company.gross_margin_pct) / max(churn_rate, 0.01), 2)
            rows.append(
                {
                    "company_id": company.company_id,
                    "company_name": company.company_name,
                    "segment": segment,
                    "avg_ltv": f"{avg_ltv:.2f}",
                    "avg_cac": f"{avg_cac:.2f}",
                    "churn_rate": f"{churn_rate:.4f}",
                    "avg_revenue": f"{avg_revenue:.2f}",
                }
            )
    return rows


def build_metric_definitions():
    return [
        {
            "metric_name": "revenue",
            "definition": "Estimated recognized revenue for the day. Approximately MRR divided by days per month, with small daily variation.",
            "formula": "(active_customers * avg_revenue_per_customer) / 30.44",
            "table_name": "growth_metrics",
            "grain": "date x company_id",
        },
        {
            "metric_name": "mrr",
            "definition": "Monthly recurring revenue estimate derived from active customers and average revenue per customer.",
            "formula": "active_customers * avg_revenue_per_customer",
            "table_name": "growth_metrics",
            "grain": "date x company_id",
        },
        {
            "metric_name": "cac",
            "definition": "Customer acquisition cost for the day.",
            "formula": "marketing_spend / new_customers",
            "table_name": "growth_metrics",
            "grain": "date x company_id",
        },
        {
            "metric_name": "ltv",
            "definition": "Customer lifetime value estimate using gross-margin-adjusted ARPU and daily churn. Churn rate is floored at 0.01 to prevent unstable spikes when daily churn is near zero.",
            "formula": "(avg_revenue_per_customer * gross_margin_pct) / max(churn_rate, 0.01)",
            "table_name": "growth_metrics",
            "grain": "date x company_id",
        },
        {
            "metric_name": "churn_rate",
            "definition": "Daily churn as a share of previous day's active customers.",
            "formula": "churned_customers / previous_active_customers",
            "table_name": "growth_metrics",
            "grain": "date x company_id",
        },
        {
            "metric_name": "conversion_rate",
            "definition": "Share of clicks that converted by channel and day.",
            "formula": "conversions / clicks",
            "table_name": "channel_performance",
            "grain": "date x company_id x channel",
        },
        {
            "metric_name": "click_through_rate",
            "definition": "Share of impressions that became clicks by channel and day.",
            "formula": "clicks / impressions",
            "table_name": "channel_performance",
            "grain": "date x company_id x channel",
        },
    ]


def build_dashboard_suggestions():
    return [
        {
            "dashboard_name": "SaaS Growth Overview",
            "chart_name": "Revenue Over Time",
            "chart_type": "Line",
            "primary_table": "growth_metrics",
            "x_axis": "date",
            "y_axis": "revenue",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "SaaS Growth Overview",
            "chart_name": "MRR and Active Customers",
            "chart_type": "Dual Axis Line",
            "primary_table": "growth_metrics",
            "x_axis": "date",
            "y_axis": "mrr, active_customers",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "Acquisition Efficiency",
            "chart_name": "CAC vs LTV",
            "chart_type": "Scatter",
            "primary_table": "growth_metrics",
            "x_axis": "cac",
            "y_axis": "ltv",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "Acquisition Efficiency",
            "chart_name": "Channel Revenue Contribution",
            "chart_type": "Stacked Bar",
            "primary_table": "channel_performance",
            "x_axis": "date",
            "y_axis": "revenue_generated",
            "filter_suggestion": "channel, company_name",
        },
        {
            "dashboard_name": "Customer Health",
            "chart_name": "New vs Churned Customers",
            "chart_type": "Clustered Column",
            "primary_table": "growth_metrics",
            "x_axis": "date",
            "y_axis": "new_customers, churned_customers",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "Customer Health",
            "chart_name": "Churn Rate Over Time",
            "chart_type": "Line",
            "primary_table": "growth_metrics",
            "x_axis": "date",
            "y_axis": "churn_rate",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "Segment Economics",
            "chart_name": "Segment LTV/CAC",
            "chart_type": "Grouped Bar",
            "primary_table": "customer_segments",
            "x_axis": "segment",
            "y_axis": "avg_ltv, avg_cac",
            "filter_suggestion": "company_name",
        },
        {
            "dashboard_name": "Segment Economics",
            "chart_name": "Segment Revenue Mix",
            "chart_type": "Stacked Bar",
            "primary_table": "customer_segments",
            "x_axis": "company_name",
            "y_axis": "avg_revenue",
            "filter_suggestion": "segment",
        },
    ]


def generate_dataset(output_dir: str, company_count: int, start_date: date, end_date: date, seed: int):
    rnd = random.Random(seed)
    companies, company_rows = build_companies(company_count, start_date, rnd)
    growth_rows = []
    channel_rows = []
    segment_rows = build_customer_segments(companies, rnd)
    metric_rows = build_metric_definitions()
    dashboard_rows = build_dashboard_suggestions()

    for company in companies:
        active_customers = company.initial_active_customers
        prev_active_customers = company.initial_active_customers
        for day in daterange(start_date, end_date):
            multiplier = growth_multiplier(company, day, start_date)
            weekly_factor = 0.92 if day.weekday() >= 5 else 1.04
            target_new_customers = company.initial_active_customers * 0.021 * multiplier * weekly_factor
            new_customers = max(1, int(round(target_new_customers + rnd.gauss(0, max(1.6, target_new_customers * 0.18)))))

            daily_churn_rate = clamp(company.base_churn_rate / 30.0, 0.001, 0.02)
            if company.growth_style == "churn_recovery" and 120 <= (day - start_date).days <= 180:
                daily_churn_rate *= 1.55
            if company.growth_style == "seasonal_b2c" and day.month in (11, 12):
                daily_churn_rate *= 0.85
            churned_customers = max(0, int(round(prev_active_customers * daily_churn_rate + rnd.gauss(0, 1.8))))
            churned_customers = min(prev_active_customers, churned_customers)

            active_customers = max(25, prev_active_customers + new_customers - churned_customers)
            # Daily recognized revenue: MRR amortized over ~30.44 days per month, with ±5% noise.
            revenue = round((active_customers * company.avg_revenue_per_customer / 30.44) * rnd.uniform(0.96, 1.05), 2)
            mrr = round(active_customers * company.avg_revenue_per_customer, 2)

            spend_factor = 0.78 + company.paid_intensity * 1.85
            marketing_spend = round(new_customers * company.avg_revenue_per_customer * spend_factor * rnd.uniform(0.86, 1.12), 2)
            cac = round(marketing_spend / max(new_customers, 1), 2)
            churn_rate = round(churned_customers / max(prev_active_customers, 1), 4)
            ltv = round((company.avg_revenue_per_customer * company.gross_margin_pct) / max(churn_rate, 0.01), 2)

            growth_rows.append(
                {
                    "date": day.isoformat(),
                    "company_id": company.company_id,
                    "company_name": company.company_name,
                    "revenue": f"{revenue:.2f}",
                    "mrr": f"{mrr:.2f}",
                    "new_customers": new_customers,
                    "churned_customers": churned_customers,
                    "active_customers": active_customers,
                    "cac": f"{cac:.2f}",
                    "ltv": f"{ltv:.2f}",
                    "marketing_spend": f"{marketing_spend:.2f}",
                    "churn_rate": f"{churn_rate:.4f}",
                }
            )

            channel_rows.extend(
                allocate_channels(
                    company=company,
                    day=day,
                    total_new_customers=new_customers,
                    total_marketing_spend=marketing_spend,
                    rnd=rnd,
                )
            )

            prev_active_customers = active_customers

    write_csv(
        os.path.join(output_dir, "companies.csv"),
        [
            "company_id",
            "company_name",
            "industry",
            "growth_style",
            "founded_date",
            "avg_revenue_per_customer",
            "gross_margin_pct",
            "initial_active_customers",
        ],
        company_rows,
    )
    write_csv(
        os.path.join(output_dir, "growth_metrics.csv"),
        [
            "date",
            "company_id",
            "company_name",
            "revenue",
            "mrr",
            "new_customers",
            "churned_customers",
            "active_customers",
            "cac",
            "ltv",
            "marketing_spend",
            "churn_rate",
        ],
        growth_rows,
    )
    write_csv(
        os.path.join(output_dir, "channel_performance.csv"),
        [
            "date",
            "company_id",
            "company_name",
            "channel",
            "impressions",
            "clicks",
            "conversions",
            "cost",
            "revenue_generated",
            "conversion_rate",
            "click_through_rate",
        ],
        channel_rows,
    )
    write_csv(
        os.path.join(output_dir, "customer_segments.csv"),
        [
            "company_id",
            "company_name",
            "segment",
            "avg_ltv",
            "avg_cac",
            "churn_rate",
            "avg_revenue",
        ],
        segment_rows,
    )
    write_csv(
        os.path.join(output_dir, "metric_definitions.csv"),
        ["metric_name", "definition", "formula", "table_name", "grain"],
        metric_rows,
    )
    write_csv(
        os.path.join(output_dir, "dashboard_suggestions.csv"),
        ["dashboard_name", "chart_name", "chart_type", "primary_table", "x_axis", "y_axis", "filter_suggestion"],
        dashboard_rows,
    )


def parse_args():
    parser = argparse.ArgumentParser(description="Generate the Solstice SaaS Growth Pack.")
    parser.add_argument(
        "--output-dir",
        default="solstice_saas_growth_pack",
        help="Directory where the CSV pack will be written.",
    )
    parser.add_argument("--companies", type=int, default=12, help="Number of synthetic companies to generate.")
    parser.add_argument("--start-date", default="2024-01-01", help="Inclusive start date in YYYY-MM-DD format.")
    parser.add_argument("--end-date", default="2024-12-31", help="Inclusive end date in YYYY-MM-DD format.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible output.")
    return parser.parse_args()


def main():
    args = parse_args()
    start_date = datetime.strptime(args.start_date, "%Y-%m-%d").date()
    end_date = datetime.strptime(args.end_date, "%Y-%m-%d").date()
    if end_date < start_date:
        raise ValueError("end-date must be on or after start-date")

    print("[*] Generating Solstice SaaS Growth Pack...")
    print(f"[*] Output Directory: {args.output_dir}")
    print(f"[*] Companies: {args.companies} | Date Range: {args.start_date} -> {args.end_date} | Seed: {args.seed}")
    generate_dataset(
        output_dir=args.output_dir,
        company_count=args.companies,
        start_date=start_date,
        end_date=end_date,
        seed=args.seed,
    )
    print("[!] Dataset pack complete.")


if __name__ == "__main__":
    main()
