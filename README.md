# Solstice DataForge Samples

Public synthetic data samples and release tooling from Solstice AI Studio.

This repository shows the shape of the SIMA/DataForge dataset system without
publishing the full private data product catalog. It includes small public
packs, release layout documentation, generator registry metadata, and package
validation utilities.

DataForge is the packaging layer behind Solstice synthetic data products:
schemas, manifests, validation reports, generator metadata, and release-ready
sample packs.

## What This Proves

- Solstice can produce synthetic datasets with stable schemas and joins.
- Public samples include documentation, metadata, and validation artifacts.
- DataForge packages can be validated before release.
- The system supports multiple domains without publishing private generator
  internals.
- Samples are small enough to inspect and useful enough to demo.

## Dataset Gallery

| Dataset | Status | Best For | Path |
| --- | --- | --- | --- |
| SaaS Growth Pack | Public sample | BI dashboards, SaaS metrics, onboarding data | `services/sima_data/datasets/saas_growth/1.0.0_public/` |
| Frontier Robotics | Public sample | Robotics task execution, reasoning traces, operations metrics | `services/sima_data/datasets/frontier_robotics/1.0.0_public/` |
| EasyAnalytica Growth | Legacy public sample | Dashboard demos and outreach examples | `services/sima_data/samples/easyanalytica_growth/1.0.0/` |
| SaaS Growth Package Contract | Validation example | DataForge package validation and grade-A release shape | `services/sima_data/examples/saas_growth_package/` |

See [docs/DATASET_GALLERY.md](docs/DATASET_GALLERY.md) for more detail.

## Included

- `services/sima_data/README.md` - release workspace overview
- `services/sima_data/SCHEMA.md` - active dataset family index
- `services/sima_data/RELEASE_LAYOUT.md` - public release rules
- `services/sima_data/dataforge/` - generator registry CLI and package validator
- `services/sima_data/tools/` - release validation utilities
- `services/sima_data/registry/generator_registry.json` - public generator inventory
- `services/sima_data/datasets/saas_growth/1.0.0_public/` - dashboard-ready SaaS growth sample
- `services/sima_data/datasets/frontier_robotics/1.0.0_public/` - robotics task execution sample
- `services/sima_data/samples/easyanalytica_growth/1.0.0/` - legacy SaaS growth sample
- `services/sima_data/examples/saas_growth_package/` - DataForge package-contract example that validates at grade A
- `docs/` - public-facing gallery, validation snapshot, and positioning notes

## Excluded

The private Solstice tree contains larger commercial datasets, archives, generated packages, local DBs, customer/outreach notes, internal artifacts, and experimental outputs. Those are intentionally excluded.

## Quick Commands

List registered generators:

```bash
python -m services.sima_data.dataforge --root services/sima_data list
```

Describe a generator:

```bash
python -m services.sima_data.dataforge --root services/sima_data describe solstice-saas-growth
```

Validate a package:

```bash
python -m services.sima_data.dataforge --root services/sima_data package validate services/sima_data/examples/saas_growth_package
```

Expected validation result for the included package-contract example:

```json
{
  "valid": true,
  "score": 100,
  "grade": "A"
}
```

## Positioning

DataForge exists because realistic enterprise AI evaluation needs connected operating data, not isolated toy tables. The public samples are small enough to inspect, but they preserve the important shape: schemas, joins, provenance, package manifests, validation reports, and use-case documentation.

## Related Repositories

- [synthetic-enterprise-ops-sample](https://github.com/Solasticeaistudio/synthetic-enterprise-ops-sample)
- [solstice-synthetic-data-catalog](https://github.com/Solasticeaistudio/solstice-synthetic-data-catalog)

## License

Dataset samples are marked in their dataset cards where applicable. Repository source is public for evaluation and demonstration. See [LICENSE.md](LICENSE.md).
