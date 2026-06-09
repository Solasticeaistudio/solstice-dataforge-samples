# Solstice Frontier Robotics Pack - Schema

Each line of `frontier_robotics_dataset.jsonl` is a self-contained episode record. The same records are mirrored as a Parquet file for fast columnar loading.

## Top-level structure

```
{
  "schema_version": str,
  "episode":        { ... },
  "robot":          { ... },
  "environment":    { ... },
  "instruction":    { ... },
  "trajectory":     [ {step}, {step}, ... ],
  "counterfactuals":[ {alt},  {alt},  ... ],
  "agent_reasoning":{ ... },
  "metrics":        { ... },
  "delta_runtime":  { ... },
  "simulation":     { ... }
}
```

## `episode`

| Field | Type | Notes |
|---|---|---|
| `episode_id` | string | `SIMA-ROBO-{000000..}` |
| `trace_id` | string | Links to `agent_reasoning.reasoning_trace_id` |
| `task_family` | enum | `pick_place`, `drawer_manipulation`, `insertion`, `deformable_manipulation` |
| `task_name` | string | e.g. `pick_block_to_bin`, `peg_in_hole`, `fold_towel_half`, `open_drawer_and_retrieve_item` |
| `difficulty` | enum | `easy`, `medium`, `hard` |
| `split` | enum | `train`, `validation`, `test` |
| `success` | bool | Episode outcome (mirrors `metrics.success`) |
| `max_steps` | int | Simulation step budget |
| `seed` | int | Per-episode deterministic seed |
| `simulated` | bool | Always `true` - synthetic generation |
| `timestamp` | ISO-8601 | Episode start time |

## `robot`

| Field | Type | Notes |
|---|---|---|
| `platform` | enum | `franka_panda`, `ur5e_mobile`, `aloha_bimanual` |
| `embodiment` | enum | `single_arm_fixed_base`, `mobile_manipulator`, `bimanual` |
| `control_mode` | enum | `ee_delta_pose`, `base_and_ee_delta`, `dual_ee_delta_pose` |
| `gripper` | enum | `parallel_jaw` (extensible in production packs) |
| `sensors` | list[str] | e.g. `["rgb","depth","joint_state","ee_pose","gripper_state"]` |
| `dof` | int | Degrees of freedom (7 / 6 / 14 depending on platform) |

## `environment`

Per-episode scene configuration.

| Field | Type | Notes |
|---|---|---|
| `scene` | string | e.g. `tabletop_bin_sorting`, `kitchen_drawer_retrieval` |
| `target_object` | string | e.g. `red_block`, `steel_peg`, `small_towel` |
| `target_zone` | string | e.g. `sorting_bin`, `staging_tray` |
| `domain_randomization` | object | Nested lighting / texture / jitter / noise / distractor controls |
| `workspace` | object | Scene-specific workspace metadata such as table height, bin count, distractor count |

## `instruction`

Structured language goal object.

| Field | Type | Notes |
|---|---|---|
| `language` | string | Natural-language goal, e.g. `"Pick up the red block and place it in the sorting bin."` |
| `subgoals` | list[str] | Rendered subgoals for staged planning or decomposition |

## `trajectory`

Ordered list of timesteps. 6-48 steps per episode.

```
{
  "t":                    int,
  "timestamp":            ISO-8601,
  "observation":          { ... },
  "action":               { ... },
  "reward":               float,
  "done":                 bool,
  "labels":               { ... },
  "termination_reason":   str | null,
  "target_object":        str,
  "target_zone":          str
}
```

### `trajectory[t].observation`

| Field | Type | Units / notes |
|---|---|---|
| `joint_positions` | list[float] | length = `robot.dof`, radians |
| `joint_velocities` | list[float] | length = `robot.dof`, rad/s |
| `ee_pose` | list[float] | 7-element (xyz + quat) end-effector pose |
| `gripper_opening_m` | float | 0-0.08 m |
| `force_proxy_n` | float | Proxy signal correlated with contact force, Newtons |
| `visibility_score` | float | 0.05-1.0 |
| `rgb_path` | string | `frames/{episode_id}/{t:04d}_rgb.png` - frames not included in this sample |
| `depth_path` | string | ditto |
| `segmentation_path` | string | ditto |
| `target_object_pose` | list[float] | 7-element target pose |

### `trajectory[t].action`

| Field | Type | Notes |
|---|---|---|
| `controller_mode` | string | Mirrors `robot.control_mode` |
| `ee_delta` | list[float] | 6-element EE command delta |
| `joint_delta` | list[float] | length = `robot.dof`, per-joint delta |
| `gripper_command` | float | 0-1 |
| `base_twist` | list[float] \| null | 3-element base command, only on mobile embodiments |

### `trajectory[t].labels`

| Field | Type | Notes |
|---|---|---|
| `skill` | enum | `approach`, `pregrasp`, `grasp`, `lift`, `transport`, `place`, `alignment`, `contact_rich`, `recovery` |
| `contact` | bool | Whether the step involves intended contact |
| `collision` | bool | Whether a collision-guard event tripped |
| `target_visible` | bool | Visibility of the target object |
| `object_state_change` | enum | `in_progress`, `placed` (success terminal), `failed` (failure terminal) |
| `failure_reason` | enum \| null | `timeout`, `misalignment`, `collision_guard`, or null |

### `trajectory[t].termination_reason`

Non-null only on the final step. Values: `success`, `timeout`, `misalignment`, `collision_guard`.

## `counterfactuals`

Top-3 MCTS-explored plan alternatives, ordered by total reward descending.

| Field | Type | Notes |
|---|---|---|
| `branch_id` | string | MCTS tree branch identifier |
| `plan_signature` | string | Arrow-joined action names, e.g. `"robot_step -> robot_step -> robot_step"` |
| `total_reward` | float | Cumulative reward under `reward_fn` |
| `confidence` | float | 0.2-0.95, derived from reward |
| `predicted_success` | bool | Reward-threshold-based prediction |

## `agent_reasoning`

| Field | Type | Notes |
|---|---|---|
| `reasoning_trace_id` | string | Links back to `episode.trace_id` |
| `phenotype` | enum | `PRECISION_FIRST`, `CONTACT_AWARE`, `RECOVERY_BIASED`, `THROUGHPUT_GUARD` |
| `genes` | list[str] | Active reasoning "genes" (e.g. `cross_reference`, `decomposition`) |
| `gene_signature` | string | 8-char hash of the gene set |
| `best_path` | list[str] | Selected MCTS branch path IDs |
| `selected_plan` | list[str] | Normalized action names for the selected plan |
| `anomalous_reasoning` | bool | Heuristic flag |
| `anomaly_explanation` | string | Textual reason, if flagged |

## `metrics`

| Field | Type | Range / notes |
|---|---|---|
| `success` | bool | Ground-truth episode outcome |
| `episode_length` | int | Number of trajectory steps |
| `progress_final` | float | 0-1, task-progress indicator |
| `pose_error_final_m` | float | Final pose error in meters |
| `path_efficiency` | float | 0.2-0.99, higher is better |
| `grasp_stability_final` | float | 0-1 |
| `recovery_count` | int | Number of explicit recovery actions |
| `collision_free` | bool | No collision-guard events |
| `failure_reason` | enum \| null | `timeout`, `misalignment`, `collision_guard`, null if success |

## `delta_runtime`

Runtime-side diagnostics from the generation pipeline (KV-cache stats, state-store memory stats). Useful for reproducing the generation environment, not for policy training.

## `simulation`

Flight-recorder metadata for the generation event - seed, generator version, and per-episode recording ID. Lets you trace any record back to the exact generator invocation that produced it.

## Cross-record invariants

- `metrics.success == True` matches last `trajectory` step has `labels.object_state_change == "placed"` and `termination_reason == "success"`
- `metrics.success == False` matches last step has `labels.object_state_change == "failed"` and `termination_reason in {timeout, misalignment, collision_guard}`
- `episode.trace_id == agent_reasoning.reasoning_trace_id`
- `len(trajectory) == metrics.episode_length`
- `counterfactuals[0].total_reward >= counterfactuals[1].total_reward >= counterfactuals[2].total_reward`
- `observation.joint_positions` and `observation.joint_velocities` length == `robot.dof` on every step

## Frame data

RGB / depth / segmentation paths in `observation.*_path` are **deterministic references**, not embedded images. This sample pack keeps the archive small. Production packs ship paired frame data generated by the same seed.
