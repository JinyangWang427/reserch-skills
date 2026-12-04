# Manual setup (no Agent tokens)

Requirements: Linux/macOS, Python 3.9+, Git 2.38+ (for merge-tree --write-tree), Node 18+ for git-syncr. Install on the machine where the actual Git clone lives (Remote SSH host, not necessarily your laptop). No Windows service is provided. Use trusted local repositories only; check the npm package/source before installing.

## 1. Configure upstream git-syncr

```bash
node -v
git --version
npm view git-syncr version repository.url
npm install -g git-syncr
git-syncr
```

If npm cannot resolve the expected package or repository, stop. Its published package was not independently installed in the development sandbox. Use a dedicated parent directory containing only the intended clone, e.g. `~/collab-project/MyRepo`, and select `~/collab-project` as syncDir. Do not choose a whole home/projects directory. The guard expects exactly one direct child and a normal `.git` directory. Do not put nested Git repos in this clone. Verify the actual scanner using `git-syncr --dry-run --verbose`.

Set notifications off and the interval to 30 seconds if the wizard accepts it. Configuration is `~/.config/git-syncr/config.json`. The documented fields are `syncDir`, `intervalSeconds`, and `notificationsEnabled`. Use the wizard to apply changes to the original scheduler; editing JSON alone may not change an installed timer.

For a dedicated read-only clone, the upstream scheduler is sufficient. It does not automatically handle divergent history or detect busy Agents. Never run it on a live development clone without cooperative locking.

## 2. Guarded development clone

Stop the original background service via the git-syncr menu (Quit & stop background sync). On Linux check `systemctl --user status git-syncr.timer` and `git-syncr.service`; on macOS check `launchctl list | grep git-syncr`. Do not proceed if the original service is still active or a sync is in flight. Keep the CLI installed and the configuration file intact. Verify that `git-syncr --dry-run --verbose` targets only the expected repo. If stopping the original service removes config, restore the JSON with the three documented fields.

```bash
S="$HOME/reserch-skills/skills/git-collaboration/scripts/collab.py"
R="$HOME/collab-project/MyRepo"
python3 "$S" --repo "$R" once
python3 "$S" --repo "$R" status
```

`once` without `--apply` fetches and reports conflicts, but does not update worktree files. In safe guarded mode, a fast-forward uses `git-syncr --verbose`. A divergence is previewed using Git merge-tree; a conflict creates a deduplicated report in `.git/collaboration/pending.json`. A conflict-free divergence is automatically merged **only** when you supply a trusted project smoke command. The guard creates a local merge commit after the test passes and never pushes. Failed tests preserve the merge in progress for inspection. Fast-forward pulls do not run a smoke test in this version. Network failures retry silently; operational errors are not sent to AI.

First try foreground watch; stop with Ctrl-C:

```bash
python3 "$S" --repo "$R" --interval 30 watch
```

Only after arranging cooperative locking for ALL writers, use `--apply` (example smoke command; replace with your own project's command):

```bash
python3 "$S" --repo "$R" --apply --interval 30 --smoke 'python -m pytest -q' watch
```

For Linux with a running user systemd manager, a transient service can keep the guard running after closing the terminal:

```bash
systemd-run --user --unit=git-collaboration --property=Restart=on-failure \
  "$(command -v python3)" "$S" --repo "$R" --apply --interval 30 watch
journalctl --user -u git-collaboration -f
systemctl --user stop git-collaboration.service
```

This example does not auto-start after reboot, and does not include a smoke test, so divergent histories that merge cleanly are deferred. A persistent user unit or launchd job can be installed manually if desired. Verify PATH (including git-syncr and node) and non-interactive Git auth in the service. User services may stop on logout if lingering is disabled. Do not enable both schedulers. On macOS use foreground watch for initial validation; a launchd plist is not bundled.

## 3. Development sessions

In another terminal, use the lock wrapper when starting CLI agents or experiments:

```bash
python3 "$S" --repo "$R" run -- claude
# or: python3 "$S" --repo "$R" run -- codex
# or: python3 "$S" --repo "$R" run -- bash
```

The lock covers the entire command/session. A pending report path is printed on entry. No new AI session is started by the guard. Exit the command/session to allow automatic pulls. Do not leave detached child processes that rely on the repository running after the wrapper exits. For VS Code GUI Agent extensions use report-only mode or hold the lock via the shell wrapper for the entire GUI development/experiment interval. Manual edits, other Git commands, other worktrees and direct git-syncr CLI runs must obey the same lock; otherwise safe automation cannot be guaranteed. Both collaborators must track the same remote branch for direct synchronization. Do not kill a lock wrapper while its child is still active.

## 4. Install just the Skill

Copy `git-collaboration/` into your chosen Agent skills directory (Claude Code: `~/.claude/skills/`; Codex: use your installation's supported skills directory). The scripts can also be run directly from the skills repository. Merely copying a Skill never starts a service.

## 5. Stop/uninstall

Stop the guard with Ctrl-C or the systemd stop command above. Ensure no guarded sessions remain. Remove the copied Skill if desired. For upstream git-syncr uninstall, stop its own timer via its menu and use `npm uninstall -g git-syncr`. The guard does not modify the repo's tracked files for installation and stores reports/lock in the Git metadata directory. Do not delete the lock file while any guard or session is active.

## 6. Multiple repositories (recommended for scattered project directories)

The multi manager is a single polling process with an explicit allowlist and per-repo cooperative locks. It uses Git directly (fetch then merge --ff-only to the fetched commit), rather than invoking git-syncr's directory-wide scanner. It requires no Node/npm configuration. Original single-repo mode remains available. Stop any existing sync scheduler touching these clones before starting.

Create a private local JSON file, e.g. ~/.config/git-collaboration/repos.json:

```json
[
  {"path": "~/project/Uni-JEPA", "apply": false},
  {"path": "/cpfsprod/kingyoung.wang/paper/diffworld", "apply": false}
]
```

Set each path to an actual Git root. Start with both apply flags false. Check once:

```bash
M="$HOME/reserch-skills/skills/git-collaboration/scripts/multi.py"
C="$HOME/.config/git-collaboration/repos.json"
python3 "$M" --config "$C" once
```

After checking the output, run one watcher (including on containers without systemd):

```bash
nohup python3 -u "$M" --config "$C" --interval 30 --apply watch > "$HOME/.config/git-collaboration/watch.log" 2>&1 </dev/null &
echo $! > "$HOME/.config/git-collaboration/watch.pid"
```

Only entries with apply=true can mutate working trees, and only when the global --apply flag is present. Set apply=true only after ensuring all writers/experiments use the cooperative lock wrapper described above. For GUI agents without that lock, keep apply=false. Add/remove entries by editing the JSON (reloaded every sweep; write atomically). Optional smoke is a trusted local command per repo; without it divergent histories that merge cleanly are deferred. A repo that is busy, dirty or has a conflict does not prevent other repos being checked. The polling is sequential, so network delays can extend the cycle; a stopped container will not restart the watcher automatically. Conflict reports are written under each clone's Git metadata as before; the watcher never starts an AI. Check the log and status command; no desktop notification is installed. To stop, verify the saved PID belongs to this watcher before sending TERM. Do not stop while a merge or smoke test is running.
