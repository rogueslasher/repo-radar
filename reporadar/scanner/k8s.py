"""
Scanner: Kubernetes / Helm Hygiene
───────────────────────────────────
• Detects helm/, charts/, deploy/, k8s/ directories
• Compares Chart.yaml appVersion against latest GitHub release tag
• Scans manifest YAMLs for hardcoded image tags that drift from latest release
• If no K8s files found → dimension skipped (weight redistributed by scorer)
"""

import re

import requests
import yaml

from reporadar.config import GITHUB_API_BASE, GITHUB_TOKEN, K8S_DIRECTORIES


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def _normalize_tag(tag: str) -> str:
    """Strip leading 'v' and whitespace for comparison."""
    return tag.strip().lstrip("v")


def _find_k8s_dir(owner: str, repo: str) -> str | None:
    """Return the first K8s-related directory found, or None."""
    for d in K8S_DIRECTORIES:
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{d}"
        resp = requests.get(url, headers=_headers(), timeout=10)
        if resp.status_code == 200:
            return d
    return None


def _get_latest_release_tag(owner: str, repo: str) -> str | None:
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/releases/latest"
    resp = requests.get(url, headers=_headers(), timeout=10)
    if resp.status_code == 200:
        return resp.json().get("tag_name")
    return None


def _fetch_file_content(owner: str, repo: str, path: str) -> str | None:
    import base64
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}"
    resp = requests.get(url, headers=_headers(), timeout=10)
    if resp.status_code == 200:
        data = resp.json()
        if data.get("content"):
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    return None


def _list_dir_recursive(owner: str, repo: str, path: str) -> list[str]:
    """Return list of file paths under *path* (non-recursive single level)."""
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}"
    resp = requests.get(url, headers=_headers(), timeout=10)
    if resp.status_code != 200:
        return []
    items = resp.json()
    if not isinstance(items, list):
        return []
    paths = []
    for item in items:
        if item["type"] == "file":
            paths.append(item["path"])
        elif item["type"] == "dir":
            paths.extend(_list_dir_recursive(owner, repo, item["path"]))
    return paths


def scan(owner: str, repo: str) -> dict:
    details: dict = {}
    flags: list[str] = []

    k8s_dir = _find_k8s_dir(owner, repo)
    if k8s_dir is None:
        return {
            "score": None,  # signals "skip this dimension"
            "details": {"k8s_detected": False},
            "flags": [],
        }

    details["k8s_detected"] = True
    details["k8s_directory"] = k8s_dir

    latest_tag = _get_latest_release_tag(owner, repo)
    details["latest_release_tag"] = latest_tag
    norm_tag = _normalize_tag(latest_tag) if latest_tag else None

    # ── Chart.yaml appVersion check ──────────────────────────────────────
    chart_score = 1.0
    all_files = _list_dir_recursive(owner, repo, k8s_dir)
    chart_files = [f for f in all_files if f.endswith("Chart.yaml")]

    if chart_files and latest_tag:
        content = _fetch_file_content(owner, repo, chart_files[0])
        if content:
            try:
                chart = yaml.safe_load(content)
                app_version = str(chart.get("appVersion", ""))
                details["chart_app_version"] = app_version
                norm_app = _normalize_tag(app_version)
                if norm_app and norm_tag and norm_app != norm_tag:
                    chart_score = 0.3
                    flags.append(
                        f"K8s drift: Chart.yaml appVersion {app_version} "
                        f"behind latest release {latest_tag}"
                    )
            except yaml.YAMLError:
                details["chart_parse_error"] = True
                chart_score = 0.5

    details["chart_score"] = round(chart_score, 3)

    # ── Manifest image-tag drift ─────────────────────────────────────────
    yaml_files = [
        f for f in all_files
        if f.endswith((".yaml", ".yml")) and not f.endswith("Chart.yaml")
    ]

    image_pattern = re.compile(r"image:\s*['\"]?(\S+)['\"]?")
    drifted_images: list[str] = []
    checked = 0

    for yf in yaml_files[:15]:  # cap to avoid API hammering
        content = _fetch_file_content(owner, repo, yf)
        if not content:
            continue
        for match in image_pattern.findall(content):
            checked += 1
            # Extract tag portion after ':'
            if ":" in match:
                img_tag = match.rsplit(":", 1)[1]
                norm_img = _normalize_tag(img_tag)
                if norm_tag and norm_img and norm_img != norm_tag and norm_img != "latest":
                    drifted_images.append(f"{match} (in {yf})")

    details["manifests_checked"] = len(yaml_files[:15])
    details["images_checked"] = checked
    details["drifted_images"] = drifted_images

    if drifted_images:
        for di in drifted_images[:3]:
            flags.append(f"Image tag drift: {di}")

    manifest_score = 1.0
    if checked and drifted_images:
        manifest_score = max(0.0, 1.0 - len(drifted_images) / checked)

    details["manifest_score"] = round(manifest_score, 3)

    score = round(0.5 * chart_score + 0.5 * manifest_score, 3)
    return {"score": score, "details": details, "flags": flags}
