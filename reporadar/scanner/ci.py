"""
Scanner: CI / GitHub Actions Coverage
──────────────────────────────────────
• Checks .github/workflows/ presence
• Fetches last run per workflow → pass / fail rate
"""

import requests

from reporadar.config import GITHUB_API_BASE, GITHUB_TOKEN


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def scan(owner: str, repo: str) -> dict:
    """Return ``{"score": float, "details": dict, "flags": list}``."""
    details: dict = {}
    flags: list[str] = []

    # ── Check if .github/workflows/ exists ───────────────────────────────────
    dir_url = (
        f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        f"/contents/.github/workflows"
    )
    dir_resp = requests.get(dir_url, headers=_headers(), timeout=15)

    if dir_resp.status_code != 200:
        return {
            "score": 0.0,
            "details": {"workflows_present": False},
            "flags": ["No GitHub Actions workflows detected"],
        }

    workflow_files = [
        f["name"] for f in dir_resp.json() if f["name"].endswith((".yml", ".yaml"))
    ]
    details["workflows_present"] = True
    details["workflow_files"] = workflow_files

    if not workflow_files:
        return {
            "score": 0.1,
            "details": details,
            "flags": ["Workflows directory exists but contains no YAML files"],
        }

    # ── Fetch workflow runs ──────────────────────────────────────────────────
    runs_url = (
        f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        f"/actions/runs?per_page=20&status=completed"
    )
    runs_resp = requests.get(runs_url, headers=_headers(), timeout=15)

    if runs_resp.status_code != 200:
        # Actions API may be disabled
        details["runs_accessible"] = False
        return {
            "score": 0.5,
            "details": details,
            "flags": ["Actions API inaccessible — scored on presence only"],
        }

    runs = runs_resp.json().get("workflow_runs", [])
    details["runs_accessible"] = True

    if not runs:
        details["recent_runs"] = 0
        return {
            "score": 0.3,
            "details": details,
            "flags": ["No completed workflow runs found"],
        }

    # Deduplicate: keep only the most recent run per workflow name
    latest_per_workflow: dict[str, dict] = {}
    for run in runs:
        name = run.get("name", "unknown")
        if name not in latest_per_workflow:
            latest_per_workflow[name] = {
                "name": name,
                "conclusion": run.get("conclusion"),
                "created_at": run.get("created_at"),
            }

    details["latest_runs"] = list(latest_per_workflow.values())
    total = len(latest_per_workflow)
    passed = sum(
        1 for r in latest_per_workflow.values()
        if r["conclusion"] == "success"
    )
    details["pass_rate"] = round(passed / total, 3) if total else 0.0

    failed_names = [
        r["name"] for r in latest_per_workflow.values()
        if r["conclusion"] != "success"
    ]
    if failed_names:
        flags.append(f"CI failures: {', '.join(failed_names)}")

    # ── Score: 40 % presence + 60 % pass rate ────────────────────────────────
    score = round(0.4 + 0.6 * details["pass_rate"], 3)

    return {"score": score, "details": details, "flags": flags}
