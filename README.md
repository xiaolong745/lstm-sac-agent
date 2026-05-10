# Gorge Chase LSTM-SAC Agent

This repository contains the final competition agent used for Tencent Kaiwu Gorge Chase. The submitted version reached **rank 25 in the preliminary round**.

The project started from the official PPO example, then evolved through several experiment lines into a recurrent discrete SAC agent with explicit map memory, tactical flash handling, and reward shaping for high-pressure treasure collection.

## Highlights

- **Algorithm path**: official PPO baseline -> discrete SAC -> SAC with explicit memory -> recurrent LSTM-SAC.
- **Model design**: multi-branch MLP encoders for heterogeneous features, followed by LSTM sequence modeling.
- **Task strategy**: shift from pure survival to high-pressure treasure conversion after the official config became more aggressive.
- **Tactical handling**: flash planning, dead-end escape checks, backtracking, post-flash follow-up, and anti-oscillation safeguards.
- **Training workflow**: local Kaiwu training, checkpoint comparison, replay-based diagnosis, and monitor-driven failure analysis.

## Final Agent Design

The final version can be summarized as:

> LSTM-SAC + explicit memory + local tactical gating for high-pressure treasure collection.

SAC learns the action preference distribution. The LSTM models short-term pursuit context. Explicit memory tracks discovered cells, revisits, resources, frontier hints, and risk summaries. Local tactical gates handle cases that are difficult to learn reliably from reward alone, such as bad flash landings, dead-end pressure, route-history retreat, and post-flash continuation.

## Development Stages

### 1. PPO environment exploration

The first stage used the official PPO example to understand the environment protocol, observation fields, action mapping, reward flow, local training, and evaluation workflow.

Early changes focused on basic reward shaping, monster avoidance, treasure approach, anti-stall behavior, and flash usage. The result was useful for learning the environment, but the score ceiling was limited.

### 2. Discrete SAC baseline

The second stage moved the main policy to discrete SAC. This improved sample reuse and made it easier to learn preferences over the 16-action space, including movement and flash actions.

This stage showed that Gorge Chase is not a single-frame decision problem. The same position can mean different things depending on recent movement, monster pressure, retreat history, and local topology.

### 3. SAC with explicit memory

The third stage added explicit single-episode memory: discovered cells, revisit pressure, remembered treasures and buffs, reachable frontier routing, and loop-survival hints.

This made the agent more stable on simpler topologies and improved exploration depth, but complex weak maps still exposed problems around dead ends, narrow paths, spawn pockets, and monster gate pressure.

### 4. Recurrent SAC and tactical experiments

The fourth stage introduced recurrent training with fixed-length sequence windows and an LSTM backbone. This helped the agent reason over short pursuit histories, flash follow-up, route commitments, and repeated retreat attempts.

At the same time, several tactical branches were explored, especially flash geometry, dead-end escape, backtracking, and local commit logic. These ideas improved some failure cases, but also showed that over-complicated rule chains can hijack the main policy.

### 5. High-pressure treasure conversion

After the official environment config became more aggressive, the objective shifted. Long survival was no longer enough: one treasure is worth 100 points, roughly equivalent to 66.7 steps.

The final training phase focused on reducing low-score episodes instead of only raising the best-case ceiling. The main failure modes were early collapse, surviving without converting treasures, premature local tactical takeover, and flash actions being judged useful but not actually available.

## Key Lessons

- PPO was effective for learning the environment, but SAC became a better fit for sample reuse and action preference learning.
- Explicit memory helped with exploration and map structure, but it was not enough for short-term pursuit dynamics.
- LSTM improved sequence understanding, especially under monster pressure and after flash actions.
- Local tactical rules are useful as guardrails, but too many hard gates can override the learned policy.
- In the high-pressure setting, reducing low-score failures was more valuable than only chasing higher peak scores.

## Repository Notes

The Kaiwu official local client expects the runnable code package under `code/`. Root-level mirrors are kept for development convenience.

Important directories:

- `code/agent_diy/`: final DIY LSTM-SAC agent.
- `code/agent_ppo/`: PPO baseline and compatibility code.
- `code/conf/`: Kaiwu runtime configuration.
- `scripts/`: helper scripts used during local development and replay diagnosis.
- `docs/`: project writeups and postmortem notes.

Training outputs, checkpoints, logs, battle artifacts, and local signature files should not be committed to GitHub. See `.gitignore`.

The public config disables checkpoint preloading by default because trained `.pkl` files are not included in this repository. To continue from a local checkpoint, place `model.ckpt-<step>.pkl` under `code/agent_diy/ckpt/` and update `code/conf/configure_app.toml`.

## Result

- Competition: Tencent Kaiwu Gorge Chase
- Preliminary result: **rank 25**
- Best behavior observed during experiments: stable 1000+ average windows, multiple 1500+ high-score episodes, and 1600+ peak episodes in local validation.
