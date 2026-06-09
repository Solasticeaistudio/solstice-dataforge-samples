---
license: cc-by-4.0
task_categories:
  - robotics
  - reinforcement-learning
  - other
language:
  - en
tags:
  - synthetic
  - robotics
  - manipulation
  - embodied-ai
  - trajectories
  - imitation-learning
  - reinforcement-learning
  - pick-and-place
  - drawer-manipulation
  - peg-in-hole
  - deformable-manipulation
  - mcts
  - reasoning-traces
pretty_name: Solstice Frontier Robotics Pack
size_categories:
  - 1K<n<10K
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/parquet/train.parquet
  - config_name: jsonl
    data_files:
      - split: train
        path: data/jsonl/train.jsonl
---

# Solstice Frontier Robotics Pack (Sample)

**A synthetic robot-manipulation trajectory dataset with reasoning traces and counterfactual alternatives.** 1,000 episodes spanning pick-and-place, drawer manipulation, peg-in-hole insertion, and deformable manipulation across 3 robot embodiments.

Built by [Solstice AI Studio](https://www.solsticestudio.ai/datasets) as a free sample of a larger commercial pack. 100% synthetic — no real robot logs, no proprietary teleoperation data.

## What makes this different

Most public robotics datasets give you trajectories. This pack gives you **trajectories + the reasoning that produced them** — every episode ships with an MCTS-derived reasoning trace, top-k counterfactual plans, and a reasoning-phenotype label. Useful if you're training a planner, evaluating a world model, or studying why agents pick one plan over another.

## What's in the box

| Section | Field | Purpose |
|---|---|---|
| `episode` | `episode_id`, `task_family`, `task_name`, `difficulty`, `split` (train/val/test), `success` | Episode-level identity + outcome |
| `robot` | `platform`, `embodiment`, `control_mode`, `gripper`, `sensors`, `dof` | Robot specification |
| `environment` | scene, target object, target zone, nested `domain_randomization`, workspace metadata | Per-episode scene configuration |
| `instruction` | Structured language goal with `language` and `subgoals` fields | Language-conditioned policy input |
| `trajectory` | Ordered timestep sequence - joint positions / velocities, EE pose, gripper, force proxy, visibility, RGB/depth/segmentation frame paths, actions, rewards, skill labels | Primary supervised / replay learning substrate |
| `counterfactuals` | Top-3 MCTS plan alternatives - branch ID, plan signature, total reward, confidence, predicted success | Plan-space comparison / world-model eval |
| `agent_reasoning` | Phenotype, genes, selected plan, best path, anomaly flags, gene signature | Planner interpretability |
| `metrics` | `success`, `progress_final`, `pose_error_final_m`, `path_efficiency`, `grasp_stability_final`, `recovery_count`, `collision_free`, `failure_reason` | Quantitative evaluation |

Format: **JSONL** (one episode per line) + **Parquet** mirror for fast loading. ~1,000 episodes, ~20,000 timesteps total.

## Robot platforms

| Platform | Embodiment | DOF | Control | Sensors |
|---|---|---|---|---|
| `franka_panda` | Single arm, fixed base | 7 | End-effector delta pose | RGB + depth + joint state + EE pose + gripper |
| `ur5e_mobile` | Mobile manipulator | 6 | Base + EE delta | RGB + depth + joint state + EE pose + base pose + LiDAR |
| `aloha_bimanual` | Bimanual | 14 | Dual EE delta pose | RGB + wrist RGB + joint state + EE pose + tactile proxy |

## Task families

- **`pick_place`** - block-to-bin sorting on a tabletop
- **`drawer_manipulation`** - open drawer, retrieve item, place in target zone
- **`insertion`** - peg-in-hole with force-controlled alignment
- **`deformable_manipulation`** - towel / cloth folding

Each task is sampled across 3 difficulty tiers with realistic distribution:

| Difficulty | Sample mix | Starting pose error | Measured success rate |
|---|---|---|---|
| Easy | ~35% | 0.018 m | 55.9% |
| Medium | ~45% | 0.032 m | 39.7% |
| Hard | ~20% | 0.052 m | 22.3% |

## Reasoning phenotypes

Every episode is generated under one of four MCTS reasoning phenotypes - a reasoning "style" that biases plan selection:

- **`PRECISION_FIRST`** - geometry + force control + vision. Prefers slower, more deliberate contact-rich trajectories.
- **`CONTACT_AWARE`** - contact-rich manipulation bias for insertion and deformable interactions.
- **`RECOVERY_BIASED`** - recovery + safety + sequencing. Reserves explicit retry / regrasp / relocalize branches.
- **`THROUGHPUT_GUARD`** - latency + efficiency + planning. Trades cycle time against catastrophic-failure margin.

The phenotype label + gene signature let you stratify evaluation by reasoning style.

## Why this dataset

**Synthetic, reproducible, scoped.** Every episode is deterministic given the seed. Regenerate, extend, or filter without touching real robot logs.

**Multiple embodiments out of the box.** Franka, UR5e mobile, and Aloha bimanual in the same schema - test policy transfer across morphologies.

**Counterfactuals, not just trajectories.** Each episode ships with the 3 best MCTS-explored alternatives. Useful for world-model evaluation, plan-space imitation learning, or studying plan divergence.

**Realistic outcome distribution.** The sample is intentionally non-degenerate: 41.6% success overall, with higher success on easier tiers and lower success on harder tiers.

**Language-conditioned from day one.** Each episode includes a structured instruction object with a natural-language goal plus subgoals, so it plugs into VLM / VLA policy training directly.

## Use cases

- Imitation learning and behavioral cloning
- World-model training and offline evaluation
- Language-conditioned manipulation policy training (VLA-style)
- Planner / MCTS benchmark
- Failure-mode analysis and recovery policy training
- Embodiment transfer experiments
- Multi-task foundation model pretraining

## Quick start

```python
import pandas as pd

df = pd.read_parquet("frontier_robotics_dataset.parquet")

# Success rate by difficulty
print(df.groupby(df["episode"].map(lambda e: e["difficulty"]))
        .apply(lambda g: g["metrics"].map(lambda m: m["success"]).mean()))

# Pull a single episode's trajectory
episode = df.iloc[0]
for step in episode["trajectory"]:
    print(step["t"], step["labels"]["skill"], step["reward"])
```

```python
# JSONL streaming if you don't want pandas
import json

with open("frontier_robotics_dataset.jsonl") as f:
    for line in f:
        record = json.loads(line)
        instruction = record["instruction"]
        traj = record["trajectory"]
        success = record["metrics"]["success"]
        # ... your training loop
```

## Data quality checklist

- Every episode has a populated `trajectory`, `counterfactuals` (top-3), `agent_reasoning`, and `metrics` block
- `metrics.success` is consistent with terminal `labels.object_state_change` and `termination_reason` on the last trajectory step
- Measured success rates stratify by difficulty (55.9% / 39.7% / 22.3% easy / medium / hard)
- Failure reasons distribute across `timeout` / `misalignment` / `collision_guard`
- Frame paths are deterministic references (`frames/{episode_id}/{t:04d}_rgb.png`) - images not included, hook into your own renderer or synthesize on demand

## Schema

See [`SCHEMA.md`](./SCHEMA.md) for full field definitions, nested-object layouts, and units.

## License

Released under **CC BY 4.0** — use freely for research, internal tooling, benchmarking, and commercial derivatives. Attribution appreciated.

Synthetic data only — no real robot logs, no teleoperation recordings, no proprietary data.

## Get the full pack

This is a **1,000-episode sample** across 4 task families and 3 robot platforms. The production pack scales to 10K–250K episode packs, custom task families (bimanual handover, tool use, articulated assembly, mobile-base navigation, long-horizon), custom robot embodiments, custom reasoning-phenotype mixes, any seed for reproducibility, and paired frame data (RGB / depth / segmentation) generated in concert with the trajectory schema.

Production packs are used by AI labs training VLA / foundation-model manipulation policies, by world-model teams for offline evaluation, and by robotics startups for policy bring-up before real-robot data collection.

**Self-serve (Stripe checkout):**
- [**Sample Scale tier — $5,000**](https://buy.stripe.com/7sY5kD2j85QTfSb5lfeEo03) — ~25K records, one subject, 72-hour delivery.

**Full pack + enterprise scope:**
- [www.solsticestudio.ai/datasets](https://www.solsticestudio.ai/datasets) - per-SKU pricing across Starter / Professional / Enterprise tiers, plus commercial licensing, custom generation, and buyer-specific variants.

**Procurement catalog:**
- [SolsticeAI Data Storefront](https://solsticeai.mydatastorefront.com) — available via Datarade / Monda.

## Citation

```bibtex
@dataset{solstice_frontier_robotics_2026,
  title        = {Solstice Frontier Robotics Pack (Sample)},
  author       = {Solstice AI Studio},
  year         = {2026},
  publisher    = {Hugging Face},
  url          = {https://huggingface.co/datasets/solsticestudioai/frontier-robotics-pack}
}
```
