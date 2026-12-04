#!/usr/bin/env python3
"""Cooperative Git sync guard for Linux/macOS. Never launches an AI or pushes."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true")


def cmd(argv, cwd, check=True):
    return subprocess.run(argv, cwd=cwd, env=ENV, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check)


class Guard:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        root = Path(self.git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
        if root != self.repo:
            raise ValueError("Pass the repository root, not a subdirectory")
        common = self.git("rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
        self.meta = Path(common) / "collaboration"
        self.meta.mkdir(exist_ok=True)
        self.report = self.meta / "pending.json"

    def git(self, *args, check=True):
        return cmd(["git", "-C", str(self.repo), *args], self.repo, check)

    @contextlib.contextmanager
    def lock(self, wait=False):
        with (self.meta / "lock").open("a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    def clear(self):
        self.report.unlink(missing_ok=True)

    def alert(self, kind, head, remote, detail):
        # The same pair of revisions and kind is announced only once.
        event = {"kind": kind, "repo": str(self.repo), "head": head,
                 "upstream": remote, "detail": detail[:12000]}
        try:
            old = json.loads(self.report.read_text())
        except (OSError, ValueError):
            old = {}
        if all(old.get(k) == event[k] for k in ("kind", "repo", "head", "upstream")):
            return
        tmp = self.report.with_suffix(".tmp")
        tmp.write_text(json.dumps(event, ensure_ascii=False, indent=2) + "\n")
        tmp.replace(self.report)
        print(f"[git-collaboration] {kind}: {self.report}", file=sys.stderr, flush=True)

    def in_progress(self):
        for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer", "BISECT_START"):
            p = self.git("rev-parse", "--path-format=absolute", "--git-path", name).stdout.strip()
            if Path(p).exists():
                return True
        return False

    def clean(self):
        return not self.git("status", "--porcelain", "--untracked-files=all").stdout

    def verify_syncr_scope(self):
        config = json.loads((Path.home() / ".config/git-syncr/config.json").read_text())
        folder = Path(config["syncDir"]).expanduser().resolve()
        if folder != self.repo.parent or set(folder.iterdir()) != {self.repo}:
            raise ValueError("git-syncr syncDir must contain only this clone; use an isolated parent directory")
        if config.get("notificationsEnabled") is not False:
            raise ValueError("Disable git-syncr notifications first")
        if not (self.repo / ".git").is_dir():
            raise ValueError("Use a normal clone, not a linked worktree")
        # The original timer must be stopped manually. All writers must honor our lock.

    def tick(self, apply=False, smoke=None, backend="syncr"):
        if backend not in ("syncr", "git"):
            raise ValueError("Unknown backend")
        with self.lock() as acquired:
            if not acquired:
                return "busy"
            head = self.git("rev-parse", "HEAD").stdout.strip()
            if self.in_progress():
                return "operation-in-progress"
            if not self.git("symbolic-ref", "-q", "HEAD", check=False).returncode == 0:
                return "detached"
            upstream = self.git("rev-parse", "--symbolic-full-name", "@{upstream}", check=False)
            if upstream.returncode:
                return "no-upstream"
            fetch = self.git("fetch", "--no-auto-gc", "--no-write-fetch-head", check=False)
            if fetch.returncode:
                return "fetch-failed"  # Network/auth failures never invoke an agent.
            remote = self.git("rev-parse", "@{upstream}").stdout.strip()
            ahead, behind = map(int, self.git("rev-list", "--left-right", "--count", f"{head}...{remote}").stdout.split())
            if not self.clean():
                return "dirty-diverged" if ahead and behind else "dirty-behind" if behind else "dirty"
            if not behind:
                self.clear()
                return "up-to-date" if not ahead else "ahead"
            if not ahead:
                self.clear()
                if not apply:
                    return "behind"
                if backend == "syncr":
                    self.verify_syncr_scope()
                    p = cmd(["git-syncr", "--verbose"], self.repo, check=False)
                else:
                    p = self.git("merge", "--ff-only", remote, check=False)
                now = self.git("rev-parse", "HEAD").stdout.strip()
                if p.returncode or now != remote:
                    return "syncr-not-confirmed" if backend == "syncr" else "ff-not-confirmed"
                return "synced"
            plan = self.git("merge-tree", "--write-tree", head, remote, check=False)
            if plan.returncode == 1:
                self.alert("merge-conflict", head, remote, plan.stdout + plan.stderr)
                return "conflict"
            if plan.returncode:
                self.alert("preflight-error", head, remote, plan.stderr)
                return "preflight-error"
            if not apply or not smoke:
                self.clear()
                return "mergeable"  # No AI needed; defer until explicit smoke configuration.
            if backend == "syncr":
                self.verify_syncr_scope()
            merge = self.git("merge", "--no-commit", "--no-ff", "--no-edit", remote, check=False)
            if merge.returncode:
                self.alert("merge-error", head, remote, merge.stdout + merge.stderr)
                return "merge-error"
            tree = self.git("write-tree").stdout.strip()
            p = cmd(["/bin/sh", "-c", smoke], self.repo, check=False)
            unchanged = (self.git("write-tree", check=False).stdout.strip() == tree
                         and self.git("diff", "--quiet", check=False).returncode == 0
                         and not self.git("ls-files", "--others", "--exclude-standard").stdout
                         and self.git("rev-parse", "HEAD").stdout.strip() == head)
            if p.returncode or not unchanged:
                self.alert("smoke-failed", head, remote, p.stdout + p.stderr)
                return "smoke-failed"  # Preserve merge and all changes for inspection.
            commit = self.git("commit", "-m", "Merge upstream after collaboration smoke test", check=False)
            if commit.returncode:
                self.alert("commit-error", head, remote, commit.stdout + commit.stderr)
                return "commit-error"
            self.clear()
            return "merged"  # No push; local merge commit only.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--apply", action="store_true", help="Opt in only after stopping original timer and arranging cooperative locking")
    parser.add_argument("--smoke", help="Trusted local shell command for divergent merges")
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("action", choices=["once", "watch", "status", "run"])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    a = parser.parse_args()
    g = Guard(a.repo)
    if a.action == "status":
        print(g.report.read_text() if g.report.exists() else "No pending conflict report")
    elif a.action == "run":
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not command:
            parser.error("run requires a command")
        with g.lock(wait=True):
            if g.report.exists():
                print(f"Pending report: {g.report}", file=sys.stderr, flush=True)
            return subprocess.call(command, cwd=g.repo)
    elif a.action == "once":
        print(g.tick(a.apply, a.smoke))
    else:
        if a.interval < 5:
            parser.error("interval must be at least five seconds")
        while True:
            try:
                g.tick(a.apply, a.smoke)
            except (OSError, ValueError, subprocess.CalledProcessError) as e:
                print(f"[git-collaboration] operational error: {type(e).__name__}", file=sys.stderr, flush=True)
            time.sleep(a.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
