# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import functools
import importlib.metadata
import json
import subprocess
from pathlib import Path


@functools.cache
def omnibus_version():
    """Commit omnibus was installed from or runs from, else its package version"""
    try:
        dist = importlib.metadata.distribution("omnibus")
    except importlib.metadata.PackageNotFoundError:
        dist = None
    if dist:
        direct_url = json.loads(dist.read_text("direct_url.json") or "{}")
        commit = direct_url.get("vcs_info", {}).get("commit_id")
        if commit:
            return commit
    # only a source checkout of omnibus, not a git repository it happens to be installed in
    srcdir = Path(__file__).parents[1]
    if (srcdir / ".git").exists():
        try:
            return subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=srcdir, text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            pass
    return dist.version if dist else "Unknown version"
