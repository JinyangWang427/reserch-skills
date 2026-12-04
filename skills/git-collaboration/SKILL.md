---
name: git-collaboration
description: Resolve Git merge or rebase conflicts and divergent histories when explicitly asked or when normal development encounters a failed pull or push. Do not invoke for routine synchronization, repository discovery, or background service configuration.
---

# Git collaboration: conflict resolution only

Routine scanning, fetching, fast-forward pulling, and scheduling are handled independently by the user's git-syncr installation. This skill never installs, configures, starts, stops, or replaces that service, scans other repositories, or launches an AI session. Do not read routine synchronization logs or poll for work. Use this skill only for a concrete Git conflict or a failed synchronization requiring resolution in the current repository.

## Resolution procedure

1. Confirm the target repository and branch. Inspect `git status`, existing merge/rebase state, the upstream, and both sides' commits and diffs. Preserve all uncommitted work. If a merge or rebase is already in progress, inspect and resolve that operation rather than starting another. For a new integration, fetch the intended upstream, inspect the merge base, and use `git merge-tree --write-tree HEAD @{upstream}` where supported to distinguish a textual conflict from merely divergent history. Do not treat dirty worktrees, missing upstreams, network failures, or authentication failures as merge conflicts.
2. Before modifying files, confirm no concurrent Agent, experiment, or background sync is operating on this working tree; coordinate a temporary pause with the user if necessary. Do not modify the synchronization configuration yourself. If uncommitted work or another operation prevents safe integration, stop and explain the blocker.
3. Prefer native Git integration when both sides can be merged without conflicts. If there is an actual conflict, inspect the base, local and incoming changes and preserve both sides' intent. Resolve only relevant files. Do not blindly select ours/theirs. Ask before choosing between incompatible model architectures, public interfaces, or ambiguous design decisions.
4. Inspect the resulting diff and unresolved paths, run the project's existing relevant smoke tests, and verify the final repository status. If tests fail, preserve the work and report the failure; do not silently discard changes. Complete the merge or rebase only when safe and consistent with the user's normal workflow.
5. Report the affected files, resolution decisions, tests and remaining blockers concisely. Push only when authorized by the user's normal development workflow. Never force-push, use reset --hard, discard local work, commit unrelated changes, or overwrite colleagues' changes.

## Scope boundary

A failed fast-forward can mean divergent commits even if Git can merge them without textual conflicts. Diagnose before using AI to edit files. Normal successful pulls need no Agent involvement. This skill does not automatically receive git-syncr notifications; invoke it when a relevant failure is surfaced during normal development or explicitly reported by the user.

Older scripts and SETUP.md in this directory describe optional guarded synchronization experiments; they are not required for this conflict-only skill and must not be invoked as part of it.
