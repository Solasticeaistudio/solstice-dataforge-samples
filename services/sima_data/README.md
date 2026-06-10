# SIMA Data Release Tree

This directory is organized as a public release workspace for SIMA synthetic
dataset samples.

## Layout

- `datasets/`: public sample dataset packs grouped as `datasets/<dataset>/<version>/`.
- `samples/`: small demo exports grouped as `samples/<dataset>/<version>/`.
- `engines/`: limited public generator examples.
- `registry/`: DataForge generator inventory and productization contract.
- `catalog/`: generated machine-readable and Markdown catalogs when present.
- `tools/`: release validation and catalog tooling.
- `docs/`: public documentation and release notes when present.

## Release Gate

Run package validation from the repository root:

```bash
python -m services.sima_data.dataforge --root services/sima_data package validate services/sima_data/examples/saas_growth_package
```

List public generator metadata:

```bash
python -m services.sima_data.dataforge --root services/sima_data list
```

The private Solstice tree includes larger commercial packs and internal release
workflows that are intentionally not included here.
