---
id: decision-123
title: The live-suite shard weights are the median of three runs of 2026-12
date: '2026-12-16T16:09:42Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
`MODULE_SECONDS` and `HOSTED_SECONDS` (decision-76, kept by decision-114) were the median of four e2e-full runs of 2026-11-24. A dozen live modules added since then had no weight and counted as the average, and the Celery-bound ones had grown: in the e2e-full runs of 2026-12-16 the slowest shard took 817 s and 736 s where the mean was 551 s and 516 s, so every release waited for one shard. The owner asked on 2026-12-16 to make the checks faster.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
**Supersedes of decision-76 (and decision-114) only the measured runs behind the weights:**

- `MODULE_SECONDS` and `HOSTED_SECONDS` are the per-module median of the e2e-full runs 49804221367, 49788421525 (2026-12-16) and 48332627421 (2026-12-09), measured as before (gap of the Actions timestamps of the ends of a module's progress lines, 30 s of seeding off the first module of a shard). Every live module has a weight; one that does not run in the shards weighs 0.
- Ten shards, the hang guard, the tier budget and the 15 % balance of decision-114 and decision-76 stay.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Split by the new weights, the slowest shard of those three runs would have taken 668, 587 and 851 s instead of 817, 736 and 994 s: about two minutes less per release run. Celery-bound modules still vary 1.5 to 2x between runs.
- The weights are refreshed the same way when the balance drifts again.
<!-- SECTION:CONSEQUENCES:END -->

## Enforcement

- `tests/quality/test_e2e_ci.py`: the weights name only live modules and split them within 15 %, also in the measured hosted seconds (as under decision-114).
