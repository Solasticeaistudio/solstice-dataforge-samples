# SIMA Data Schema Index

This file is the current schema index for the cleaned SIMA data tree. Older notes were preserved in `docs/SCHEMA_legacy.md`.

## Active Dataset Families

| Dataset | Version | Primary path | Notes |
| --- | --- | --- | --- |
| Aestrea ARC-T | `3.0.0-aestrea-arc-t` | `datasets/aestrea_arc_t/3.0.0/` | DeFi risk-to-execution telemetry. The older `2.0.0` validation split is archived. |
| Automotive Seed | `1.0.0-automotive` | `datasets/automotive_seed/1.0.0/` | Automotive event and reasoning traces. |
| Biotech Seed | `1.0.0-biotech` | `datasets/biotech_seed/1.0.0/` | Biotech reasoning traces with public sample under `samples/biotech_seed/1.0.0/`. |
| Pharma Seed | `1.0.0-pharma` | `datasets/pharma_seed/1.0.0/` | PBM and drug-pricing telemetry. The regenerated 1k sample is under `samples/pharma_seed/1.0.0/`. |
| SIMA Coding Agent | `1.0.0-sima-coder-mcts` | `datasets/sima_coding_agent/2.5M/` | 2.5M-row coding-agent parquet partitions plus seed sample under `samples/sima_coding_agent/1.0.0/`. |
| Frontier Robotics | `1.0.0-frontier-robotics` | `datasets/frontier_robotics/1.0.0_public/` | Public robotics reasoning traces with JSONL and Parquet mirrors. |
| Frontier Multiverse | `1.0.0-frontier-multiverse` | `datasets/frontier_multiverse/1.0.0/` | Data-center resilience and reasoning traces. |
| Behavioral Health | `1.0.0-sima-behavioral-health-ops` | `datasets/behavioral_health/1.0.0/` | Operational health-system pack with audits and manifests. |
| Residential Energy | `1.0.0-sima-residential-energy-fleet` | `datasets/residential_energy/1.0.0/` | Residential fleet operations pack with audits and manifests. |
| Synthetic Enterprise Operations | `1.0.0-solstice-enterprise-ops` | `datasets/synthetic_enterprise_operations/1.0.0/` | Relational enterprise ops pack with MVP, platform, and sample variants. |
| Nemesis Cyber Security | partitioned parquet | `datasets/nemesis_cyber_security/2.5M/` | Partitioned parquet cyber-security traces. |
| Neuro | manifest-defined | `datasets/neuro/1.0.0/` | NPY window arrays plus JSONL metadata. |

## Canonical Record Contract

New or regenerated datasets should expose these fields either directly or through a documented nested path:

- `schema_version`
- stable record id such as `record_id`, `event.id`, or `episode.episode_id`
- trace id when available, such as `event.trace_id` or `episode.trace_id`
- deterministic split where relevant: `train`, `validation`, or `test`
- generator provenance through a manifest, audit report, or `simulation` object

The release validator enforces JSONL parseability, schema-version drift checks for active Aestrea files, duplicate ids, duplicate no-id text signatures, manifest path sanity, UTF-8 text readability, Parquet metadata readability, CSV readability, and NPY readability.

