# Generator Registry

The generator registry is the first DataForge control plane. It turns the current SIMA data generator folder from a set of loose scripts into a product inventory that can be used by DataForge, the future SDK, API routes, product pages, and sales packaging.

## Files

- `generator_registry.json`: curated source of truth for generator families, source scripts, domains, outputs, prompts, and standardization status.
- `../dataforge/contracts.py`: dependency-free Python contracts for `DatasetSpec`, `GeneratorManifest`, `GenerationResult`, `ValidationReport`, and the `SolsticeGenerator` protocol.
- `../tools/validate_generator_registry.py`: release gate for registry structure and source-path drift.

## Maturity Labels

- `public_sample`: already suitable for public sample packaging.
- `candidate`: useful generator with active output, but still needs a standard wrapper or package contract.
- `production_candidate`: high-value generator that should be wrapped early for commercial use.
- `prototype`: promising but not yet buyer-ready.
- `legacy`: retained for provenance or future extraction, not a current product surface.

## Standardization Status

Each generator tracks four flags:

- `registry_complete`: the entry has enough metadata for discovery and product planning.
- `standard_cli`: the script accepts predictable generation arguments.
- `standard_package`: output already matches the DataForge package layout.
- `needs_wrapper`: a DataForge wrapper should be built before SDK/API exposure.

## Target Package Layout

Every standardized generator should eventually produce:

```text
dataset-package/
  manifest.json
  README.md
  synthetic_data_statement.md
  data_dictionary.csv
  validation_report.md
  license.md
  tables/
  exports/
  notebooks/
  sdk/
  sales/
```

The registry is intentionally conservative: it records what exists now and marks what still needs wrapping.

## CLI

List registered generators:

```powershell
python -m services.sima_data.dataforge --root services\sima_data list
```

Generate the first standardized package:

```powershell
python -m services.sima_data.dataforge --root services\sima_data generate solstice-saas-growth --output-dir services\sima_data\generated_packages\solstice_saas_growth_pack --companies 12 --start-date 2024-01-01 --end-date 2024-12-31 --seed 42
```

Legacy aliases resolve through the registry, so `easyanalytica-growth` still points to `solstice-saas-growth`.

Generate a small Nemesis Cyber trace package:

```powershell
python -m services.sima_data.dataforge --root services\sima_data generate nemesis-cyber-v4 --output-dir services\sima_data\generated_packages\nemesis_cyber_v4 --count 500 --seed 42
```

Generate a small Aestrea ARC-T DeFi telemetry package:

```powershell
python -m services.sima_data.dataforge --root services\sima_data generate aestrea-arc-t --output-dir services\sima_data\generated_packages\aestrea_arc_t --count 500 --seed 42
```

Inspect generation jobs:

```powershell
python -m services.sima_data.dataforge --root services\sima_data jobs list
python -m services.sima_data.dataforge --root services\sima_data jobs show <job_id>
```
