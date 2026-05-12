"""
Scanner: Release Cadence & Changelog Presence
──────────────────────────────────────────────
• Average gap between last N releases
• Days since most-recent release
• Changelog body presence
"""

from datetime import datetime, timezone

import requests

from reporadar.config import (
    GITHUB_API_BASE,
    GITHUB_TOKEN,
    RELEASE_FETCH_COUNT,
    RELEASE_GAP_IDEAL,
    RELEASE_MAX_GAP_DAYS,
    RELEASE_STALE_DAYS,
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

    url = (
        f"{GITHUB_API_BASE}/repos/{owner}/{repo}/releases"
        f"?per_page={RELEASE_FETCH_COUNT}"
    )
    resp = requests.get(url, headers=_headers(), timeout=15)

    if resp.status_code != 200 or not resp.json():
        return {
            "score": 0.0,
            "details": {"error": "No releases found"},
            "flags": ["No releases published"],
        }

    releases = resp.json()
    details["release_count"] = len(releases)

    # ── Days since latest release ────────────────────────────────────────────
    latest_date = releases[0].get("published_at") or releases[0]["created_at"]
    days_since_latest = _days_since(latest_date)
    details["days_since_latest"] = days_since_latest
    details["latest_tag"] = releases[0].get("tag_name", "unknown")

    if days_since_latest > RELEASE_STALE_DAYS:
        flags.append(f"Release cadence: {days_since_latest} days since last release")

    # Recency sub-score (0–1)
    if days_since_latest <= RELEASE_GAP_IDEAL:
        recency = 1.0
    elif days_since_latest >= RELEASE_MAX_GAP_DAYS:
        recency = 0.0
    else:
        recency = 1.0 - (days_since_latest - RELEASE_GAP_IDEAL) / (
            RELEASE_MAX_GAP_DAYS - RELEASE_GAP_IDEAL
        )

    details["recency"] = round(recency, 3)

    # ── Average gap between releases ─────────────────────────────────────────
    dates = []
    for r in releases:
        d = r.get("published_at") or r.get("created_at")
        if d:
            dates.append(datetime.fromisoformat(d.replace("Z", "+00:00")))

    avg_gap = 0
    if len(dates) >= 2:
        gaps = [
            (dates[i] - dates[i + 1]).days for i in range(len(dates) - 1)
        ]
        avg_gap = sum(gaps) / len(gaps)
    details["avg_gap_days"] = round(avg_gap, 1)

    # Cadence sub-score
    if avg_gap <= RELEASE_GAP_IDEAL:
        cadence = 1.0
    elif avg_gap >= RELEASE_MAX_GAP_DAYS:
        cadence = 0.0
    else:
        cadence = 1.0 - (avg_gap - RELEASE_GAP_IDEAL) / (
            RELEASE_MAX_GAP_DAYS - RELEASE_GAP_IDEAL
        )
    details["cadence"] = round(cadence, 3)

    # ── Changelog presence ───────────────────────────────────────────────────
    changelogs_present = sum(
        1 for r in releases if (r.get("body") or "").strip()
    )
    changelog_ratio = changelogs_present / len(releases) if releases else 0
    details["changelog_ratio"] = round(changelog_ratio, 3)

    if not (releases[0].get("body") or "").strip():
        flags.append("Latest release has no changelog text")

    # ── Final score ──────────────────────────────────────────────────────────
    score = round(0.35 * recency + 0.35 * cadence + 0.30 * changelog_ratio, 3)

    return {"score": score, "details": details, "flags": flags}
