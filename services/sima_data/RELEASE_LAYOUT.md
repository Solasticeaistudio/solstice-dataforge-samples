# SIMA Data Release Layout

The active release tree is intentionally split from historical generation output.

## Active

- `datasets/<dataset>/<version>/`: canonical full datasets and buyer-facing packs.
- `samples/<dataset>/<version>/`: small samples, lead magnets, media exports, and demo subsets.
- `engines/`: generator and audit scripts only.
- `registry/`: DataForge generator registry, package contract notes, and generator maturity metadata.
- `tools/validate_sima_release.py`: quality gate and catalog generator.
- `tools/validate_generator_registry.py`: quality gate for generator inventory and source-path drift.

## Archived

The `archive/` directory keeps material that should not be shipped as an active release:

- `archive/aestrea_arc_t/2.0.0/`: old Aestrea validation split with v2 schema.
- `archive/pharma_seed/broken_2026-04-28/`: malformed 1k Pharma sample that was replaced.
- `archive/frontier_robotics/internal_v2_duplicate/`: duplicate internal Robotics pack retained for traceability.
- `archive/frontier_multiverse/*_test/`: test exports retained outside the active pack.
- `archive/generated_engine_results/`: generated outputs previously mixed into the engine folder.
- `archive/generated_packages/`: generated zip packages.
- `archive/prometheus/` and `archive/accidental_nested_output/`: local DB and accidental nested output artifacts.

## Release Rules

- Active JSONL files must parse completely.
- Active schema versions must match their dataset version.
- Active packs should use relative manifest and audit paths.
- Generated caches, bytecode, DBs, and zips do not belong in `datasets/`, `samples/`, or `engines/`.
- Buyer-facing docs should be UTF-8 and free of mojibake artifacts.
