---
name: review
description: Use when reviewing a working tree or pull request.
---

# Review the change against its contract

Establish what is being reviewed. For a branch targeting `main`, compare the feature head with the merge base of the intended target. For a local handoff, `git diff HEAD` includes staged and unstaged tracked changes; `git status --short --untracked-files=all` also identifies new files that must be read separately. A read-only review leaves the working tree and index alone.

Check two questions separately:

1. **Does it meet the requirement?** Read the original task and applicable domain row in [AGENTS.md](../../AGENTS.md). Follow a concrete input through the producer and its actual consumers. For example, closing both exits from B must leave the van with eight scooters and no full completion time. A test that checks only `status == "partial"` misses a lost load. Distinguish an observed defect from missing coverage and an unimplemented proposal.
2. **Does it fit the repository?** Compare the changed code with the neighboring [Python](../python-style/SKILL.md) or [JavaScript](../javascript-style/SKILL.md) and [shared contracts](../references/data-contracts.md). Check units, deterministic ordering, independence between runs, and the local and hosted callers that use a changed field. For documentation, resolve links relative to the file containing them and check named commands and examples against source.

Report findings in order of impact. For each, give the file and location, triggering input, expected and observed behavior, and a check that distinguishes them. Label suggestions separately. If no defect is found, say what was reviewed, which checks ran, and which paths remain unverified. A read-only review ends with findings. For an authorized publication, follow the [handoff and PR checks](../publication/SKILL.md).
