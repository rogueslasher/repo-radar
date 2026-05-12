"""
Scanner: Community Signals
──────────────────────────
• Checks presence of CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md,
  issue templates, PR templates
• Checks if discussions or wiki is enabled (repo metadata)
"""

import requests

from reporadar.config import COMMUNITY_FILES, GITHUB_API_BASE, GITHUB_TOKEN


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def _file_exists(owner: str, repo: str, path: str) -> bool:
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}"
    resp = requests.get(url, headers=_headers(), timeout=10)
    return resp.status_code == 200


def scan(owner: str, repo: str) -> dict:
    details: dict = {}
    flags: list[str] = []

    present: list[str] = []
    missing: list[str] = []

    for path in COMMUNITY_FILES:
        if _file_exists(owner, repo, path):
            present.append(path)
        else:
            missing.append(path)

    details["community_files_present"] = present
    details["community_files_missing"] = missing

    file_ratio = len(present) / len(COMMUNITY_FILES) if COMMUNITY_FILES else 1.0
    details["file_ratio"] = round(file_ratio, 3)

    repo_url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
    repo_resp = requests.get(repo_url, headers=_headers(), timeout=15)

    bonus = 0
    bonus_possible = 2

    if repo_resp.status_code == 200:
        meta = repo_resp.json()
        has_wiki = meta.get("has_wiki", False)
        has_discussions = meta.get("has_discussions", False)
        details["has_wiki"] = has_wiki
        details["has_discussions"] = has_discussions
        if has_wiki:
            bonus += 1
        if has_discussions:
            bonus += 1
    else:
        details["has_wiki"] = None
        details["has_discussions"] = None

    bonus_score = bonus / bonus_possible
    details["feature_bonus"] = round(bonus_score, 3)

    if missing:
        flags.append(f"Missing community files: {', '.join(missing)}")

    score = round(0.8 * file_ratio + 0.2 * bonus_score, 3)
    return {"score": score, "details": details, "flags": flags}
