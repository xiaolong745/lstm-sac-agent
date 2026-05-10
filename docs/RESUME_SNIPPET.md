# Resume Snippet

## One-line Version

Built a recurrent discrete SAC agent for Tencent Kaiwu Gorge Chase, combining LSTM sequence modeling, explicit map memory, tactical flash handling, and reward shaping; achieved **rank 25 in the preliminary round**.

## Bullet Version

- Developed a reinforcement-learning agent for Tencent Kaiwu Gorge Chase, progressing from the official PPO baseline to a recurrent discrete SAC policy.
- Designed a multi-branch MLP + LSTM model to encode hero state, monster pressure, map topology, resource targets, legal actions, risk summaries, and recent action history.
- Implemented explicit episode memory for discovered cells, revisit pressure, remembered resources, frontier routing, and loop-survival signals.
- Added tactical decision logic for flash planning, dead-end escape, route-history backtracking, post-flash follow-up, and anti-oscillation handling.
- Performed reward shaping and monitor-driven failure analysis to shift the policy from pure survival toward high-pressure treasure conversion.
- Analyzed low-score episodes and reduced floor failures caused by early collapse, missed treasure windows, and premature local tactical takeover.
- Built local training and replay workflows for checkpoint selection, performance monitoring, and regression diagnosis.
- Achieved **top 25 preliminary ranking** with multiple 1500+ local validation episodes and 1600+ peak episodes.

## Project Summary Version

Tencent Kaiwu Gorge Chase reinforcement-learning project. I started from the official PPO example, migrated the main policy to discrete SAC, and eventually built a recurrent LSTM-SAC agent with explicit map memory and tactical decision gates. The final agent learned to balance survival, treasure collection, flash usage, retreat, and local topology risk under a high-pressure pursuit environment, reaching **rank 25 in the preliminary round**.

