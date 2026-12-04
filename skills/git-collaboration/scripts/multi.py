#!/usr/bin/env python3
"""Manage explicitly enrolled clones independently; no AI calls, no pushes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from collab import Guard


def load_config(path):
    entries = json.loads(Path(path).expanduser().read_text())
    if not isinstance(entries, list):
        raise ValueError("Expected a JSON list of repository objects")
    seen = set()
    result = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"path", "apply", "smoke"}:
            raise ValueError("Each entry must contain path and optional apply/smoke")
        if not isinstance(entry.get("path"), str) or not entry["path"]:
            raise ValueError("Invalid path")
        path = Path(entry["path"]).expanduser().resolve()
        apply = entry.get("apply", False)
        smoke = entry.get("smoke")
        if type(apply) is not bool or (smoke is not None and not isinstance(smoke, str)):
            raise ValueError("apply must be boolean; smoke must be a string")
        if path in seen:
            raise ValueError(f"Duplicate repository: {path}")
        seen.add(path)
        result.append((path, apply, smoke))
    return result


def sweep(entries, enable_apply=False):
    for path, apply, smoke in entries:
        try:
            guard = Guard(path)
            state = guard.tick(apply=enable_apply and apply, smoke=smoke, backend="git")
        except subprocess.CalledProcessError as e:
            detail = (e.stderr or "").strip().splitlines()
            state = f"operational-error: {detail[0][:300] if detail else type(e).__name__}"
        except (OSError, ValueError) as e:
            state = f"operational-error: {str(e)[:300]}"
        yield str(path), state


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True)
    p.add_argument("--interval", type=int, default=30)
    p.add_argument("--apply", action="store_true", help="Enable mutation only for explicitly opted-in, cooperatively locked repos")
    p.add_argument("action", choices=["once", "watch"])
    a = p.parse_args()
    if a.interval < 5:
        p.error("interval must be at least 5 seconds")
    previous = {}
    while True:
        try:
            entries = load_config(a.config)
        except (OSError, ValueError) as e:
            print(f"[git-collaboration] config error: {e}", file=sys.stderr, flush=True)
            return 2
        current = dict(sweep(entries, a.apply))
        for path, state in current.items():
            if a.action == "once" or (state.startswith("operational-error") and previous.get(path) != state):
                print(f"{path}: {state}", flush=True)
        previous = current
        if a.action == "once":
            return 0
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main())
