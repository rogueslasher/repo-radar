"""
Scanner: Documentation Freshness & Completeness
─────────────────────────────────────────────────
• README recency (days since last commit that touched it)
• README completeness (word count + required-section presence)
"""

import re
from datetime import datetime, timezone

import requests

from reporadar.config import (
    GITHUB_API_BASE,
    GITHUB_TOKEN,
    README_MIN_WORDS,
    README_REQUIRED_SECTIONS,
    README_STALE_DAYS,
)


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def _days_since(iso_date: str) -> int:
    """Return days between *iso_date* and now (UTC)."""
    dt = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - dt).days


# ──────────────────────────────────────────────────────────────────────────────

def scan(owner: str, repo: str) -> dict:
    """Return ``{"score": float, "details": dict, "flags": list}``."""
    details: dict = {}
    flags: list[str] = []

    # 1. Fetch README content ─────────────────────────────────────────────────
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/readme"
    resp = requests.get(url, headers=_headers(), timeout=15)

    if resp.status_code != 200:
        return {
            "score": 0.0,
            "details": {"error": "README not found"},
            "flags": ["No README detected"],
        }

    readme_meta = resp.json()
    # Decode content (base64)
    import base64
    content = base64.b64decode(readme_meta.get("content", "")).decode(
        "utf-8", errors="replace"
    )
    word_count = len(content.split())
    details["word_count"] = word_count

    # 2. Check completeness ───────────────────────────────────────────────────
    found_sections: list[str] = []
    for section in README_REQUIRED_SECTIONS:
        # Match markdown headings: # Install, ## Installation, etc.
        pattern = rf"^#{1,4}\s+.*{section}"
        if re.search(pattern, content, re.IGNORECASE | re.MULTILINE):
            found_sections.append(section)

    details["required_sections_found"] = found_sections
    details["required_sections_missing"] = [
        s for s in README_REQUIRED_SECTIONS if s not in found_sections
    ]

    completeness = 0.0
    # Word-count sub-score (0–0.5)
    if word_count >= README_MIN_WORDS:
        completeness += 0.5
    else:
        completeness += 0.5 * (word_count / README_MIN_WORDS)
        flags.append(f"README is thin ({word_count} words, minimum {README_MIN_WORDS})")

    # Section sub-score (0–0.5)
    if README_REQUIRED_SECTIONS:
        completeness += 0.5 * (
            len(found_sections) / len(README_REQUIRED_SECTIONS)
        )

    details["completeness"] = round(completeness, 3)

    # 3. Fetch recency — last commit touching README ──────────────────────────
    readme_path = readme_meta.get("path", "README.md")
    commits_url = (
        f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits"
        f"?path={readme_path}&per_page=1"
    )
    commits_resp = requests.get(commits_url, headers=_headers(), timeout=15)

    recency_score = 1.0
    if commits_resp.status_code == 200 and commits_resp.json():
        last_date = commits_resp.json()[0]["commit"]["committer"]["date"]
        days = _days_since(last_date)
        details["days_since_readme_update"] = days

        if days > README_STALE_DAYS:
            recency_score = max(0.0, 1.0 - (days - README_STALE_DAYS) / 365)
            flags.append(f"README not updated in {days} days")
    else:
        details["days_since_readme_update"] = None
        recency_score = 0.5  # unknown → neutral

    details["recency"] = round(recency_score, 3)

    # 4. Final score ──────────────────────────────────────────────────────────
    score = round(0.5 * completeness + 0.5 * recency_score, 3)

    return {"score": score, "details": details, "flags": flags}
