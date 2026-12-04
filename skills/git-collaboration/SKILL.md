---
name: git-collaboration
description: Resolve shared Git repository synchronization conflicts and coordinate with a zero-token background git-syncr guard. Use when a pending conflict report exists, when Git push/pull reports divergence, or when asked to safely synchronize concurrent development. Do not launch an AI for routine synchronization.
---

# Git collaboration

## Agent rules

- Work only on the explicitly requested repository and tracked branch. Do not install or reconfigure background services unless requested.
- Before editing, read the pending report with `python3 <skill>/scripts/collab.py --repo "$PWD" status` (read-only). Use `git status`, `git log --left-right HEAD...@{upstream}`, `git diff` and the merge base to understand both changes. A version divergence is not necessarily a textual conflict.
- If using a guarded terminal session, its launcher already holds the cooperative lock. Do not run the guard's `run` command recursively or start another sync process inside that session.
- If actual conflict exists, preserve both sides' intent, resolve only relevant files, run the project's trusted smoke test, and report the result. Ask before choosing incompatible public interfaces or model architecture. Never force-push, discard changes, or automatically push from a background service. Do not automatically commit unrelated business edits.
- If a smoke test failed, inspect the preserved merge state. Do not blindly abort a merge after subsequent edits. Finish or abort deliberately after checking what will be lost. Push only as part of the user's normal authorized development workflow.
- No AI calls, autonomous agents, or periodic prompting are required by this skill. A pending report is read on the next normal session; routine Git operations are silent.

## Human setup (Linux/macOS)

See `SETUP.md` for manual install and guarded mode. The original git-syncr daemon has no cooperative Agent lock. For a live development clone, never run its unmodified timer alongside the guard. Use only a single guard scheduler and launch all writers/experiments under its lock, or use report-only mode. IDE extensions do not automatically acquire the lock. This is cooperative, not an enforced OS file lock.

## Validation

`python3 -m unittest discover -s <skill>/tests -v` runs local temporary Git repository tests. The npm delegate is mocked with Git fast-forward behavior; install/service/real-package integration must be checked on the target machine.

For multiple clones at arbitrary paths, see SETUP.md section 6 and scripts/multi.py. It uses native Git per repository instead of the global git-syncr scanner; no additional AI calls. Do not run both schedulers over the same clones.
