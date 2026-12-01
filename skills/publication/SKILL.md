---
name: publication
description: Use when preparing a handoff, commit, or pull request.
---

# Hand off or publish a change

1. [Review](../review/SKILL.md) the complete scoped diff, including new files. Exclude unrelated edits, generated `dist/` output, dependency directories and machine-specific settings. Leave other people's work intact. For a docs change, follow each changed local link, including heading fragments, from the document that contains it.
2. Run the acceptance case and applicable [checks](../testing/SKILL.md) from the root. For a fresh hosted build, use `npm ci` and `npm run build` as in the [README](../../README.md#build-the-shared-site). Record the exit status and any skips or limits. A build creates a site; it neither tests a browser session nor deploys the site.
3. Hand off the entry point, changed contract and consumers, checks actually run with their results, and remaining gaps. For example: “`find_path` still returns one duration per edge. The simulator detour test passed; hosted playback was not exercised.” A local-only assignment ends here, with no staging, commit, push or PR.
4. When publication is authorized, prepare the [required changelog entry](../../docs/changelog.md) for this commit and compare it with `git diff --cached` on the feature branch. Its bold opening must match the intended commit subject exactly. Preserve both sets of entries when resolving a merge, and add the merge commit's own entry. Record future algorithms in the [options log](../../docs/solutions_potential.md).
5. Push the feature branch and open a PR against `main` under the [team's review policy](../../AGENTS.md). In the PR, give the behavior change, a reproducible check and any unverified paths. Verify the base, head and requested reviewers on the opened PR; wait for a teammate's approval before merging. A PR does not authorize deploying the hosted site.
