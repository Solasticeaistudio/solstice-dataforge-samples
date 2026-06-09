"""DataForge wrapper for the Solstice SaaS Growth Pack generator."""

from __future__ import annotations

import csv
import importlib.util
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from services.sima_data.dataforge.contracts import (
    DatasetSpec,
    EntitySpec,
    ExportResult,
    FieldSpec,
    GenerationResult,
    GeneratorManifest,
    LabelSpec,
    RelationshipSpec,
    ScenarioMixSpec,
    TableSpec,
    ValidationReport,
)
from services.sima_data.dataforge.registry import GeneratorRegistry


JsonDict = dict[str, Any]

TABLES = [
    "companies",
    "growth_metrics",
    "channel_performance",
    "customer_segments",
    "metric_definitions",
    "dashboard_suggestions",
]


def sima_data_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_legacy_module(root: Path):
    script_path = root / "engines" / "dataset_engines" / "generate_easyanalytica_growth_dataset.py"
    spec = importlib.util.spec_from_file_location("_solstice_saas_growth_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy SaaS growth generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeSaaSGrowthGenerator:
    """Standard wrapper around the legacy SaaS growth CSV generator."""

    generator_id = "solstice-saas-growth"
    domain = "saas_growth"
    version = "1.0.0"

    def __init__(self, root: str | Path | None = None, registry: GeneratorRegistry | None = None) -> None:
        self.root = Path(root).resolve() if root is not None else sima_data_root()
        self.registry = registry or GeneratorRegistry.load(self.root / "registry" / "generator_registry.json")
        self.registry_entry = self.registry.get(self.generator_id)

    def describe(self) -> GeneratorManifest:
        entry = self.registry_entry
        return GeneratorManifest(
            generator_id=str(entry["generator_id"]),
            name=str(entry["name"]),
            domain=self.domain,
            version=self.version,
            description=str(entry["description"]),
            source_path=str(entry["source"]["path"]),
            maturity=str(entry["maturity"]),
            supported_outputs=list(entry["supported_outputs"]),
            sample_prompts=list(entry.get("sample_prompts", [])),
            capabilities=dict(entry.get("capabilities", {})),
        )

    def config_schema(self) -> JsonDict:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "output_dir": {
                    "type": "string",
                    "description": "Package directory to create. Defaults to generated_packages/solstice_saas_growth_pack.",
                },
                "companies": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10000,
                    "default": 12,
                },
                "start_date": {
                    "type": "string",
                    "format": "date",
                    "default": "2024-01-01",
                },
                "end_date": {
                    "type": "string",
                    "format": "date",
                    "default": "2024-12-31",
                },
                "seed": {
                    "type": "integer",
                    "default": 42,
                },
            },
        }

    def design(self, prompt: str, context: JsonDict | None = None) -> DatasetSpec:
        metadata = {"prompt": prompt}
        if context:
            metadata["context"] = context

        return DatasetSpec(
            dataset_id="solstice-saas-growth-pack",
            domain=self.domain,
            use_case="Dashboard-ready SaaS growth analytics, BI demos, and RevOps workflow testing.",
            description=(
                "A synthetic operating dataset for SaaS revenue, acquisition, retention, "
                "segment economics, and dashboard onboarding workflows."
            ),
            entities=[
                EntitySpec(
                    name="company",
                    description="Synthetic SaaS company with industry, growth profile, economics, and customer base.",
                    id_field="company_id",
                ),
                EntitySpec(
                    name="marketing_channel",
                    description="Acquisition channel with impressions, clicks, conversions, spend, and attributed revenue.",
                ),
                EntitySpec(
                    name="customer_segment",
                    description="SMB, Mid-Market, and Enterprise segment economics per company.",
                ),
            ],
            tables=[
                TableSpec(
                    name="companies",
                    entity="company",
                    description="Master company dimension.",
                    fields=[
                        FieldSpec("company_id", "string", "Stable primary key for the company."),
                        FieldSpec("company_name", "string", "Synthetic company name."),
                        FieldSpec("industry", "string", "SaaS industry category."),
                        FieldSpec("growth_style", "category", "Synthetic profile driving growth behavior."),
                    ],
                ),
                TableSpec(
                    name="growth_metrics",
                    entity="company",
                    description="Daily company-level SaaS metrics.",
                    fields=[
                        FieldSpec("date", "date", "Observation date."),
                        FieldSpec("company_id", "string", "Foreign key to companies."),
                        FieldSpec("mrr", "decimal", "Monthly recurring revenue."),
                        FieldSpec("new_customers", "integer", "Customers acquired on the day."),
                        FieldSpec("churned_customers", "integer", "Customers lost on the day."),
                        FieldSpec("active_customers", "integer", "Active customer count at day end."),
                    ],
                ),
                TableSpec(
                    name="channel_performance",
                    entity="marketing_channel",
                    description="Daily acquisition channel performance by company.",
                ),
                TableSpec(
                    name="customer_segments",
                    entity="customer_segment",
                    description="Segment-level CAC, LTV, churn, and revenue economics.",
                ),
                TableSpec(name="metric_definitions", description="Self-documenting SaaS metric formulas."),
                TableSpec(name="dashboard_suggestions", description="Starter chart and dashboard recipes."),
            ],
            relationships=[
                RelationshipSpec("company_growth_metrics", "growth_metrics", "company_id", "companies", "company_id"),
                RelationshipSpec("company_channel_performance", "channel_performance", "company_id", "companies", "company_id"),
                RelationshipSpec("company_customer_segments", "customer_segments", "company_id", "companies", "company_id"),
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.65,
                edge=0.2,
                anomaly=0.1,
                failure=0.05,
                rare_events=["churn_recovery", "capital_infusion", "enterprise_lumpy_quarter_end"],
            ),
            labels=[
                LabelSpec("growth_style", "category", "Synthetic company growth narrative."),
                LabelSpec("dashboard_name", "category", "Suggested dashboard workflow."),
            ],
            output_formats=["csv"],
            validation_profile="saas_growth_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(
            config.get("output_dir")
            or self.root / "generated_packages" / "solstice_saas_growth_pack"
        )
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        tables_dir = output_dir / "tables"
        tables_dir.mkdir(parents=True, exist_ok=True)
        for child in tables_dir.glob("*.csv"):
            child.unlink()

        start_date = datetime.strptime(str(config.get("start_date", "2024-01-01")), "%Y-%m-%d").date()
        end_date = datetime.strptime(str(config.get("end_date", "2024-12-31")), "%Y-%m-%d").date()
        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")

        company_count = int(config.get("companies", 12))
        seed = int(config.get("seed", 42))

        legacy = _load_legacy_module(self.root)
        legacy.generate_dataset(
            output_dir=str(tables_dir),
            company_count=company_count,
            start_date=start_date,
            end_date=end_date,
            seed=seed,
        )

        self._write_package_docs(output_dir, company_count, start_date.isoformat(), end_date.isoformat(), seed)
        validation = self.validate(output_dir)
        self._write_validation_report(output_dir, validation)

        data_paths = [tables_dir / f"{table}.csv" for table in TABLES]
        row_count = sum(self._count_rows(path) for path in data_paths if path.exists())
        return GenerationResult(
            generator_id=self.generator_id,
            package_path=output_dir,
            manifest_path=output_dir / "manifest.json",
            data_paths=data_paths,
            row_count=row_count,
            metadata={
                "companies": company_count,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "seed": seed,
                "validation_valid": validation.valid,
            },
        )

    def validate(self, package_path: str | Path) -> ValidationReport:
        package = Path(package_path)
        tables_dir = package / "tables"
        issues: list[JsonDict] = []
        metrics: JsonDict = {"tables": {}}

        rows_by_table: dict[str, list[dict[str, str]]] = {}
        for table in TABLES:
            path = tables_dir / f"{table}.csv"
            if not path.exists():
                issues.append({"severity": "high", "table": table, "message": "missing table CSV"})
                continue
            rows = self._read_csv(path)
            rows_by_table[table] = rows
            metrics["tables"][table] = {"rows": len(rows), "columns": len(rows[0]) if rows else 0}
            if not rows:
                issues.append({"severity": "high", "table": table, "message": "table has no rows"})

        companies = rows_by_table.get("companies", [])
        company_ids = {row["company_id"] for row in companies if row.get("company_id")}

        for table in ("growth_metrics", "channel_performance", "customer_segments"):
            for row_index, row in enumerate(rows_by_table.get(table, []), start=2):
                company_id = row.get("company_id")
                if company_id not in company_ids:
                    issues.append(
                        {
                            "severity": "high",
                            "table": table,
                            "row": row_index,
                            "message": f"orphan company_id: {company_id}",
                        }
                    )

        self._validate_non_negative(rows_by_table, issues)
        self._validate_channel_bounds(rows_by_table.get("channel_performance", []), issues)
        self._validate_reconciliations(rows_by_table, issues, metrics)

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        if format != "csv":
            raise ValueError("Solstice SaaS Growth wrapper currently exports csv packages only")
        package = Path(package_path)
        return ExportResult(format="csv", output_path=package / "tables", metadata={"tables": TABLES})

    def _write_package_docs(
        self,
        package: Path,
        company_count: int,
        start_date: str,
        end_date: str,
        seed: int,
    ) -> None:
        for folder in ("exports", "notebooks", "sdk", "sales"):
            (package / folder).mkdir(exist_ok=True)

        manifest = {
            "package_id": "solstice-saas-growth-pack",
            "title": "Solstice SaaS Growth Pack",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "tables": [f"tables/{table}.csv" for table in TABLES],
            "config": {
                "companies": company_count,
                "start_date": start_date,
                "end_date": end_date,
                "seed": seed,
            },
        }
        (package / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        readme = f"""# Solstice SaaS Growth Pack

A dashboard-ready synthetic SaaS metrics package for BI demos, RevOps analytics, product onboarding, and SaaS growth workflow testing.

## Contents

- `tables/companies.csv`
- `tables/growth_metrics.csv`
- `tables/channel_performance.csv`
- `tables/customer_segments.csv`
- `tables/metric_definitions.csv`
- `tables/dashboard_suggestions.csv`

## Generation Config

- Companies: {company_count}
- Date range: {start_date} to {end_date}
- Seed: {seed}
- Synthetic data only: no real company, customer, or personal data

## Join Keys

- `companies.company_id = growth_metrics.company_id`
- `companies.company_id = channel_performance.company_id`
- `companies.company_id = customer_segments.company_id`
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. This package does not contain "
            "real customer records, real company records, real financial transactions, or "
            "proprietary source data.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = []
        for table, fields in {
            "companies": ["company_id", "company_name", "industry", "growth_style", "founded_date"],
            "growth_metrics": ["date", "company_id", "revenue", "mrr", "new_customers", "churned_customers", "active_customers", "cac", "ltv"],
            "channel_performance": ["date", "company_id", "channel", "impressions", "clicks", "conversions", "cost", "revenue_generated"],
            "customer_segments": ["company_id", "segment", "avg_ltv", "avg_cac", "churn_rate", "avg_revenue"],
            "metric_definitions": ["metric_name", "definition", "formula", "table_name", "grain"],
            "dashboard_suggestions": ["dashboard_name", "chart_name", "chart_type", "primary_table", "x_axis", "y_axis"],
        }.items():
            for field_name in fields:
                rows.append({"table": table, "field": field_name, "description": ""})

        with (package / "data_dictionary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["table", "field", "description"])
            writer.writeheader()
            writer.writerows(rows)

    def _write_validation_report(self, package: Path, report: ValidationReport) -> None:
        lines = ["# Validation Report", "", f"Valid: {report.valid}", "", "## Metrics", ""]
        for table, metrics in report.metrics.get("tables", {}).items():
            lines.append(f"- {table}: {metrics['rows']} rows, {metrics['columns']} columns")
        lines.extend(["", "## Issues", ""])
        if report.issues:
            for issue in report.issues:
                lines.append(f"- [{issue['severity']}] {issue.get('table', 'package')}: {issue['message']}")
        else:
            lines.append("- No validation issues found.")
        (package / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    @staticmethod
    def _read_csv(path: Path) -> list[dict[str, str]]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    @staticmethod
    def _count_rows(path: Path) -> int:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return max(0, sum(1 for _ in handle) - 1)

    @staticmethod
    def _to_int(value: str) -> int:
        return int(float(value))

    @staticmethod
    def _to_float(value: str) -> float:
        return float(value)

    def _validate_non_negative(self, rows_by_table: dict[str, list[dict[str, str]]], issues: list[JsonDict]) -> None:
        numeric_fields = {
            "growth_metrics": ["revenue", "mrr", "new_customers", "churned_customers", "active_customers", "cac", "ltv", "marketing_spend", "churn_rate"],
            "channel_performance": ["impressions", "clicks", "conversions", "cost", "revenue_generated", "conversion_rate", "click_through_rate"],
            "customer_segments": ["avg_ltv", "avg_cac", "churn_rate", "avg_revenue"],
        }
        for table, fields in numeric_fields.items():
            for row_index, row in enumerate(rows_by_table.get(table, []), start=2):
                for field in fields:
                    value = row.get(field)
                    if value in (None, ""):
                        issues.append({"severity": "high", "table": table, "row": row_index, "message": f"missing numeric field: {field}"})
                        continue
                    if self._to_float(value) < 0:
                        issues.append({"severity": "high", "table": table, "row": row_index, "message": f"negative value in {field}"})

    def _validate_channel_bounds(self, channel_rows: list[dict[str, str]], issues: list[JsonDict]) -> None:
        for row_index, row in enumerate(channel_rows, start=2):
            impressions = self._to_int(row["impressions"])
            clicks = self._to_int(row["clicks"])
            conversions = self._to_int(row["conversions"])
            if impressions < clicks or clicks < conversions:
                issues.append(
                    {
                        "severity": "high",
                        "table": "channel_performance",
                        "row": row_index,
                        "message": "expected impressions >= clicks >= conversions",
                    }
                )

    def _validate_reconciliations(
        self,
        rows_by_table: dict[str, list[dict[str, str]]],
        issues: list[JsonDict],
        metrics: JsonDict,
    ) -> None:
        channel_totals: dict[tuple[str, str], dict[str, float]] = {}
        for row in rows_by_table.get("channel_performance", []):
            key = (row["date"], row["company_id"])
            bucket = channel_totals.setdefault(key, {"conversions": 0.0, "cost": 0.0})
            bucket["conversions"] += self._to_float(row["conversions"])
            bucket["cost"] += self._to_float(row["cost"])

        checked = 0
        for row_index, row in enumerate(rows_by_table.get("growth_metrics", []), start=2):
            key = (row["date"], row["company_id"])
            totals = channel_totals.get(key)
            if totals is None:
                issues.append({"severity": "high", "table": "growth_metrics", "row": row_index, "message": "missing channel totals for date/company"})
                continue
            checked += 1
            if int(round(totals["conversions"])) != self._to_int(row["new_customers"]):
                issues.append({"severity": "high", "table": "growth_metrics", "row": row_index, "message": "channel conversions do not match new_customers"})
            if abs(totals["cost"] - self._to_float(row["marketing_spend"])) > 0.2:
                issues.append({"severity": "high", "table": "growth_metrics", "row": row_index, "message": "channel cost does not match marketing_spend"})

        metrics["reconciliations"] = {"growth_rows_checked": checked}
