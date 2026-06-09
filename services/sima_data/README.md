# SIMA Data Release Tree

This directory is organized as a release workspace for SIMA synthetic datasets.

## Layout

- `datasets/`: active, canonical dataset packs grouped as `datasets/<dataset>/<version>/`.
- `samples/`: public samples, lead magnets, and small demo exports grouped as `samples/<dataset>/<version>/`.
- `engines/`: generator and audit code used to produce the datasets.
- `registry/`: DataForge generator inventory and productization contract.
- `archive/`: stale, broken, duplicate, generated, or historical outputs. The release validator skips this by default.
- `catalog/`: generated machine-readable and Markdown catalogs.
- `tools/`: release validation and catalog tooling.
- `docs/`: commercial notes, historical schema notes, and launch collateral.

## Release Gate

Run the validator from the repository root:

```powershell
python services\sima_data\tools\validate_sima_release.py --root services\sima_data
```

The validator writes:

- `catalog/sima_data_catalog.json`
- `catalog/sima_data_catalog.md`

Use `--strict` when preparing a buyer-facing package.

Validate the DataForge generator inventory:

```powershell
python services\sima_data\tools\validate_generator_registry.py --root services\sima_data
```

List and run standardized DataForge generators:

```powershell
python -m services.sima_data.dataforge --root services\sima_data list
python -m services.sima_data.dataforge --root services\sima_data generate solstice-saas-growth --output-dir services\sima_data\generated_packages\solstice_saas_growth_pack
python -m services.sima_data.dataforge --root services\sima_data generate nemesis-cyber-v4 --output-dir services\sima_data\generated_packages\nemesis_cyber_v4 --count 500
python -m services.sima_data.dataforge --root services\sima_data generate aestrea-arc-t --output-dir services\sima_data\generated_packages\aestrea_arc_t --count 500
python -m services.sima_data.dataforge --root services\sima_data generate frontier-robotics --output-dir services\sima_data\generated_packages\frontier_robotics --count 100
python -m services.sima_data.dataforge --root services\sima_data generate frontier-multiverse --output-dir services\sima_data\generated_packages\frontier_multiverse --count 100
python -m services.sima_data.dataforge --root services\sima_data generate automotive-seed --output-dir services\sima_data\generated_packages\automotive_seed --count 100
python -m services.sima_data.dataforge --root services\sima_data package validate services\sima_data\generated_packages\frontier_robotics
python -m services.sima_data.dataforge --root services\sima_data package score services\sima_data\generated_packages\frontier_robotics
python -m services.sima_data.dataforge --root services\sima_data package catalog services\sima_data\generated_packages
python -m services.sima_data.dataforge --root services\sima_data doctor
python -m services.sima_data.dataforge --root services\sima_data jobs list
```
