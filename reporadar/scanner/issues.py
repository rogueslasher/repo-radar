"""
Scanner: Issue Health
─────────────────────
• Close ratio  (closed / total)
• Average age of open issues
• Stale-issue penalty (open > 180 days)
"""

from datetime import datetime, timezone

import requests

from reporadar.config import (
    GITHUB_API_BASE,
    GITHUB_TOKEN,
    ISSUE_FETCH_COUNT,
    ISSUE_STALE_DAYS,
)


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def _days_since(iso_date: str) -> int:
    dt = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - dt).days


def scan(owner: str, repo: str) -> dict:
    """Return ``{"score": float, "details": dict, "flags": list}``."""
    details: dict = {}
    flags: list[str] = []

    # ── Fetch issue counts via search API ────────────────────────────────────
    # Open issues (excluding PRs)
    open_url = (
        f"{GITHUB_API_BASE}/search/issues"
        f"?q=repo:{owner}/{repo}+type:issue+state:open&per_page=1"
    )
    closed_url = (
        f"{GITHUB_API_BASE}/search/issues"
        f"?q=repo:{owner}/{repo}+type:issue+state:closed&per_page=1"
    )

    open_resp = requests.get(open_url, headers=_headers(), timeout=15)
    closed_resp = requests.get(closed_url, headers=_headers(), timeout=15)

    if open_resp.status_code != 200 or closed_resp.status_code != 200:
        return {
            "score": 0.5,
            "details": {"error": "Could not fetch issue counts"},
            "flags": ["Issue data unavailable"],
        }

    open_count = open_resp.json().get("total_count", 0)
    closed_count = closed_resp.json().get("total_count", 0)
    total = open_count + closed_count

    details["open"] = open_count
    details["closed"] = closed_count
    details["total"] = total

    # Close ratio
    close_ratio = closed_count / total if total else 1.0
    details["close_ratio"] = round(close_ratio, 3)

    # ── Sample open issues for average age & stale count ─────────────────────
    sample_url = (
        f"{GITHUB_API_BASE}/repos/{owner}/{repo}/issues"
        f"?state=open&per_page={ISSUE_FETCH_COUNT}&sort=created&direction=asc"
    )
    sample_resp = requests.get(sample_url, headers=_headers(), timeout=15)

    avg_age = 0
    stale_count = 0
    if sample_resp.status_code == 200:
        issues = [
            i for i in sample_resp.json()
            if "pull_request" not in i  # exclude PRs
        ]
        if issues:
            ages = [_days_since(i["created_at"]) for i in issues]
            avg_age = sum(ages) / len(ages)
            stale_count = sum(1 for a in ages if a > ISSUE_STALE_DAYS)

    details["avg_open_age_days"] = round(avg_age, 1)
    details["stale_issues"] = stale_count

    if stale_count:
        flags.append(
            f"{stale_count} open issues older than {ISSUE_STALE_DAYS} days"
        )

    # ── Score ────────────────────────────────────────────────────────────────
    # close_ratio contributes 60 %, stale penalty 40 %
    stale_penalty = 0.0
    if open_count:
        stale_penalty = min(1.0, stale_count / max(open_count, 1))

    score = round(0.6 * close_ratio + 0.4 * (1.0 - stale_penalty), 3)

    return {"score": score, "details": details, "flags": flags}
