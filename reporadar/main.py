#!/usr/bin/env python3
"""
RepoRadar — CLI entry point
────────────────────────────
Usage:
    python main.py owner/repo
    python main.py owner/repo --format json
    python main.py owner/repo --output ./reports
"""

import argparse
import io
import json
import os
import sys
import time

# Ensure stdout can handle UTF-8 on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer, encoding="utf-8", errors="replace"
        )

from reporadar.scanner import docs, releases, issues, ci, community, k8s
from reporadar.report import scorer, renderer


# ── Ordered scanner registry ────────────────────────────────────────────────
SCANNERS = {
    "docs":      docs,
    "releases":  releases,
    "issues":    issues,
    "ci":        ci,
    "community": community,
    "k8s":       k8s,
}

DIMENSION_LABELS = {
    "docs":      "Documentation",
    "releases":  "Releases",
    "issues":    "Issue Health",
    "ci":        "CI Coverage",
    "community": "Community",
    "k8s":       "K8s / Helm",
}


def _parse_repo(repo_str: str) -> tuple[str, str]:
    """Parse 'owner/repo' or full GitHub URL into (owner, repo)."""
    repo_str = repo_str.strip().rstrip("/")
    # Handle full URLs
    if "github.com" in repo_str:
        parts = repo_str.split("github.com/")[-1].split("/")
        if len(parts) >= 2:
            return parts[0], parts[1]
    # Handle owner/repo
    if "/" in repo_str:
        parts = repo_str.split("/")
        return parts[0], parts[1]
    print(f"Error: cannot parse repo '{repo_str}'. Use owner/repo format.")
    sys.exit(1)


def _status_icon(score) -> str:
    if score is None:
        return "⊘"
    if score >= 0.7:
        return "✅"
    if score >= 0.4:
        return "⚠️"
    return "❌"


def main():
    parser = argparse.ArgumentParser(
        prog="reporadar",
        description="Scan a GitHub repository across 6 health dimensions.",
    )
    parser.add_argument(
        "repo",
        help="GitHub repository in owner/repo format or full URL",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown", "both"],
        default="both",
        help="Output format (default: both)",
    )
    parser.add_argument(
        "--output",
        default=".",
        help="Output directory for reports (default: current dir)",
    )
    args = parser.parse_args()

    owner, repo = _parse_repo(args.repo)

    print()
    print("╔══════════════════════════════════════════════════╗")
    print("║            🔭  R E P O R A D A R               ║")
    print("╚══════════════════════════════════════════════════╝")
    print(f"  Scanning: {owner}/{repo}")
    print()

    # ── Run each scanner ─────────────────────────────────────────────────
    dimension_results: dict[str, dict] = {}

    for dim_name, scanner_mod in SCANNERS.items():
        label = DIMENSION_LABELS[dim_name]
        print(f"  ⏳ {label}...", end="", flush=True)
        start = time.time()
        try:
            result = scanner_mod.scan(owner, repo)
        except Exception as exc:
            result = {
                "score": 0.0,
                "details": {"error": str(exc)},
                "flags": [f"{label} scanner error: {exc}"],
            }
        elapsed = time.time() - start
        dimension_results[dim_name] = result

        score = result.get("score")
        if score is None:
            print(f" skipped ({elapsed:.1f}s)")
        else:
            print(f" {score:.2f} {_status_icon(score)} ({elapsed:.1f}s)")

    # ── Score ────────────────────────────────────────────────────────────
    scored = scorer.compute(dimension_results)

    print()
    print(f"  ══ Composite Score: {scored['composite_score']:.2f} / 1.00 ══")
    print()

    if scored["flags"]:
        print("  Flags:")
        for flag in scored["flags"]:
            print(f"    ⚑ {flag}")
        print()

    # ── Render reports ───────────────────────────────────────────────────
    if args.format in ("json", "both"):
        json_path, _ = renderer.render(owner, repo, scored, args.output)
        if args.format == "json":
            # Also dump to stdout
            payload = {
                "repo": f"{owner}/{repo}",
                **scored,
            }
            print(json.dumps(payload, indent=2, default=str))
        else:
            print(f"  📄 JSON:     {json_path}")

    if args.format in ("markdown", "both"):
        _, md_path = renderer.render(owner, repo, scored, args.output)
        print(f"  📝 Markdown: {md_path}")

    print()


if __name__ == "__main__":
    main()
