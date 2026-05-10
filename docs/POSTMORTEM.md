# Postmortem: From PPO Baseline to LSTM-SAC Treasure Agent

This project started as a direct modification of the official PPO example and ended as a recurrent SAC agent with explicit memory and local tactical gating. The final version reached **rank 25 in the preliminary round**.

## Stage 1: PPO as environment exploration

The first stage was not about building the strongest model. It was about understanding the Kaiwu environment.

We used the official PPO example to clarify observation fields, legal actions, reward flow, local training, and local evaluation. We added basic reward shaping, simple monster avoidance, treasure approach, anti-stall logic, and early flash handling.

The performance was only moderate. PPO helped us run experiments quickly, but the policy tended to become conservative and had trouble with flash timing, narrow paths, dead ends, and bad spawn positions.

The main value of this stage was clarity. We learned that the repeated hard cases were not random: narrow corridors, dead ends, spawn pockets, gate blocking, and treasure bait kept appearing.

## Stage 2: Moving to SAC

The second stage moved the main line from PPO to discrete SAC.

SAC made better use of historical experience through replay and was a better fit for learning preferences over the 16-action space. It also gave us more room to learn when to move, retreat, chase treasure, or consider flash.

This stage also exposed the limitation of single-frame MLP policies. Gorge Chase is not decided by one observation. The same grid position can be safe or dangerous depending on the previous few steps, monster movement, whether the hero is retreating, and whether the local topology is closing.

## Stage 3: SAC with explicit memory

The third stage added explicit single-episode memory.

We tracked discovered cells, revisit pressure, remembered treasures, remembered buffs, frontier hints, loop-survival cues, and route-related summaries. This made the agent more structured. It could explore more consistently, reduce some loops, and perform well on maps with simpler topology.

However, explicit memory still struggled with complex weak-map situations. It could tell the agent where it had been, but it could not fully answer whether the next few steps would lead to being trapped.

## Stage 4: LSTM-SAC and tactical chains

The fourth stage introduced recurrent SAC with LSTM sequence modeling. The model no longer learned only from isolated transitions; it learned from short windows of recent behavior.

This improved cases involving continuous monster pressure, repeated retreat, post-flash movement, and route commitment. The agent began to look more like it was reading the situation rather than only reacting to the current frame.

At the same time, we experimented with local tactical chains: flash planning, flash landing geometry, dead-end escape, route-history backtracking, post-flash follow-up, and anti-oscillation logic.

These mechanisms helped in specific cases, but they also created a new problem: if the thresholds were too aggressive, the tactical chain could take over the main policy too early. The agent would enter a defensive local mode, miss treasure windows, and sometimes turn a recoverable game into a low-score game.

## Stage 5: High-pressure treasure conversion

The official configuration later became more aggressive: more treasures, earlier monster pressure, longer flash cooldown, and a shorter practical scoring horizon.

This changed the target. Pure survival was no longer enough. One treasure gives 100 points, which is roughly equal to 66.7 steps. A policy that lives slightly longer but misses one or two treasures can be worse than a policy that takes calculated risks.

The final phase focused on raising the floor rather than only increasing the peak. We analyzed low-score episodes and found several repeated failure modes:

- early collapse from bad spawn or narrow topology,
- survival without converting nearby treasures,
- premature tactical takeover,
- flash being evaluated as useful but not actually available,
- pressure states shutting down treasure pursuit too aggressively.

The final patches were intentionally conservative. We softened flash blocking, allowed manageable pressure-treasure windows, and tightened when local tactical modes could take over. The goal was not to produce flashier high-score episodes, but to reduce the number of 200-700 point failures.

## Final Version

The final agent is best described as:

> LSTM-SAC + explicit memory + local tactical gating for high-pressure treasure collection.

SAC learns the policy. LSTM models short-term pursuit context. Explicit memory captures map and resource history. Tactical gates handle high-risk local cases such as dead ends, flash escape, route-history retreat, and post-flash continuation.

The final version is not a pure RL agent and not a pure rule agent. It is a hybrid system where rules act as guardrails, while the learned policy still owns the main behavior.

## What Worked

- SAC improved sample efficiency and action preference learning compared with the early PPO line.
- Explicit memory improved map exploration and resource pursuit.
- LSTM helped with short-term pursuit dynamics.
- Tactical logic helped with flash and dead-end edge cases.
- Low-score analysis was more useful than only watching peak scores.

## What Did Not Fully Work

- Heavy tactical chains were hard to balance and could override the main policy.
- Weak maps remained stochastic and sensitive to spawn position.
- Hidden-map generalization was still a risk because some improvements relied on handcrafted local topology priors.
- Training monitor curves were noisy because local training sampled random maps and random starts.

## Main Lesson

The biggest lesson was not "add more rules" or "use a larger model".

The useful pattern was:

> Let the model learn the main policy, use memory to provide context, and use rules only as guardrails for failure cases that reward alone does not teach reliably.

In this task, being strong is not just surviving longer. It is converting safe windows into treasure while avoiding local positions where the next few steps become unwinnable.

