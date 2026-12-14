"""Project configuration: .gdr/config.json deep-merged over DEFAULT_CONFIG."""
import copy
import os
from pathlib import Path

from .util import load_json

DIRNAME = ".gdr"

DEFAULT_CONFIG = {
    "project": "my-game",
    "repo": "..",  # path to the game repo, relative to the .gdr directory
    "base": "origin/main",
    "global_cap": 10,
    "stagger": 2,
    "min_free_gb": 3,
    "tiers": {
        "fast": {"adapter": "manual", "cap": 6, "quiet_ok_min": 25, "model": "fast-coder"},
        "integrator": {"adapter": "manual", "cap": 2, "quiet_ok_min": 60, "model": "strong-coder"},
        "top": {"adapter": "manual", "cap": 4, "quiet_ok_min": 40, "model": "top-model"},
        "art": {"adapter": "manual", "cap": 2, "quiet_ok_min": 60, "model": "art-worker"},
    },
    "routing": {
        "code": "fast", "enemy": "fast", "boss": "fast", "ui": "fast", "vfx": "fast",
        "weapon": "fast", "upgrade": "fast", "test": "fast", "doc": "fast", "music": "fast",
        "data": "fast", "module": "fast", "review": "fast",
        "wiring": "integrator", "integration": "integrator", "run-system": "integrator",
        "balance": "top", "sim": "top", "refactor": "top",
        "art": "art",
    },
    "default_tier": "fast",
    "ladder": ["fast", "integrator", "top"],
    "adapters": {"manual": {"type": "manual"}},
    "brief": {
        "progress_dir": "docs/progress",
        "project_line": "",
        "extra_rules": [],
        "worker_tests": "targeted",  # or "suite": make workers run the whole suite (slow; see docs/verify.md)
        "always_run": [],  # checks every worker runs whatever it touches, for example the asset-contract tests
        "worker_timeout_min": 60,
    },
    "audit": {
        "stale_hours": 6,  # review/verified/landing longer than this is flagged
        "kinds": ["art", "music"],  # card kinds checked for use, besides new-files-only cards
        "ignore_prefixes": ["tests/", "docs/"],
        "skip_suffixes": [".md", ".uid", ".import", ".txt", ".json"],
        "min_stem_len": 4,
    },
    "verify": {
        "test_commands": [],
        "timeout_s": 1800,
        "gitleaks": "gitleaks",
        "require_gitleaks": False,
        "private_patterns_extra": {},
        "private_patterns_disable": [],
        "eyes_required_kinds": ["art"],
        "apply_3way": False,
        "allow_symlinks": False,
        "env_passthrough": [],  # extra variables test commands may see (BASE_ENV always passes)
        "env": {},
    },
    "land": {
        "remote": "origin",
        "base_branch": "main",
        "branch_prefix": "gdr/",
        "merge_method": "merge",
        "auto_merge": False,
        "checks_wait_s": 120,  # how long to wait for CI checks to appear on a new PR
    },
}


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def find_root(start=None):
    """Return the .gdr directory: $GDR_DIR, or the first .gdr found walking up from start."""
    env = os.environ.get("GDR_DIR")
    if env:
        return Path(env).resolve()
    here = Path(start or os.getcwd()).resolve()
    for p in [here, *here.parents]:
        if (p / DIRNAME).is_dir():
            return p / DIRNAME
    return None


def load_config(root):
    root = Path(root)
    user = load_json(root / "config.json", {}) or {}
    cfg = deep_merge(DEFAULT_CONFIG, user)
    # tiers, routing, ladder and adapters are replaced, not merged, when the user
    # gives them, so a project can drop the default tiers entirely.
    for key in ("tiers", "routing", "ladder", "adapters"):
        if key in user:
            cfg[key] = copy.deepcopy(user[key])
    return cfg


def repo_path(root, cfg):
    return (Path(root) / cfg.get("repo", "..")).resolve()
