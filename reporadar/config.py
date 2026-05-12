"""
RepoRadar configuration — GitHub token, dimension weights, thresholds.
"""

import os

# ─── GitHub API ──────────────────────────────────────────────────────────────
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_API_BASE = "https://api.github.com"

# ─── Dimension weights (must sum to 1.0) ─────────────────────────────────────
DEFAULT_WEIGHTS = {
    "docs":      0.20,
    "releases":  0.20,
    "issues":    0.15,
    "ci":        0.20,
    "community": 0.10,
    "k8s":       0.15,
}

# ─── Thresholds ──────────────────────────────────────────────────────────────

# docs.py
README_STALE_DAYS = 180          # README untouched for this long → penalty
README_MIN_WORDS  = 200          # Below this → flagged as "thin"
README_REQUIRED_SECTIONS = [     # Headings we look for (case-insensitive)
    "install",
    "usage",
]

# releases.py
RELEASE_FETCH_COUNT   = 5        # How many recent releases to inspect
RELEASE_GAP_IDEAL     = 30       # Days — ideal cadence between releases
RELEASE_STALE_DAYS    = 90       # Days since last release before penalty
RELEASE_MAX_GAP_DAYS  = 365      # Beyond this the cadence score bottoms out

# issues.py
ISSUE_STALE_DAYS      = 180      # Open issues older than this are "stale"
ISSUE_FETCH_COUNT     = 100      # Open issues to sample for average age

# ci.py  (no special thresholds — presence + pass rate)

# community.py
COMMUNITY_FILES = [
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    ".github/ISSUE_TEMPLATE",
    ".github/PULL_REQUEST_TEMPLATE.md",
]

# k8s.py
K8S_DIRECTORIES = [              # Directories that signal K8s usage
    "helm",
    "charts",
    "deploy",
    "k8s",
]
