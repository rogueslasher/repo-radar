# RepoRadar

![RepoRadar](https://img.shields.io/badge/RepoRadar-v1.0.0-blue)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)

## What it does

RepoRadar is a CLI tool that takes any GitHub repository URL, analyzes it across 6 health dimensions, scores each from 0.0 to 1.0, and produces a composite health report in both JSON and Markdown formats. One of its unique features is the **Kubernetes/Helm dimension**, which detects drift between release tags and deployed manifests.

```text
╔══════════════════════════════════════════════════╗
║            🔭  R E P O R A D A R               ║
╚══════════════════════════════════════════════════╝
 

  Scanning: argoproj/argo-cd

   Documentation... 0.75  (4.2s)
   Releases... 1.00  (2.3s)
   Issue Health... 0.79  (9.6s)
   CI Coverage... 0.90  (4.7s)
   Community... 0.68 (12.6s)
   K8s / Helm... skipped (6.7s)

  ══ Composite Score: 0.84 / 1.00 ══

  Flags:
    ⚑ 100 open issues older than 180 days
    ⚑ CI failures: Copilot code review
    ⚑ Missing community files: CODE_OF_CONDUCT.md, .github/PULL_REQUEST_TEMPLATE.md

  📄 JSON:     ./examples/argoproj-argo-cd-2026-05-12.json
  📝 Markdown: ./examples/argoproj-argo-cd-2026-05-12.md
```

## Usage

**Prerequisites:**
- Python 3.11+
- A GitHub Personal Access Token (for rate limit & API access)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your GitHub token
export GITHUB_TOKEN=your_token

# 3. Run the scanner
python -m reporadar.main kubernetes/kubernetes
python -m reporadar.main argoproj/argo-cd --format json
python -m reporadar.main fastapi/fastapi --output ./reports
```

## Use as a GitHub Action

Other developers can integrate RepoRadar directly into their own GitHub workflows — no installation required.

### Basic Usage

```yaml
name: Repo Health Check
on:
  workflow_dispatch:

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - name: Run RepoRadar
        uses: rogueslasher/repo-radar@v1
        with:
          github-token: ${{ secrets.GITHUB_TOKEN }}
```

By default, this scans the current repository (`${{ github.repository }}`).

### Inputs

| Input          | Required | Default                    | Description                                   |
|----------------|----------|----------------------------|-----------------------------------------------|
| `repo`         | No       | `${{ github.repository }}` | Repository to scan (`owner/repo`)             |
| `github-token` | No       | `${{ github.token }}`      | GitHub token for API access                   |
| `format`       | No       | `both`                     | Output format: `json`, `markdown`, or `both`  |
| `output`       | No       | `./reports`                | Directory to write report files to            |

### Outputs

| Output             | Description                               |
|--------------------|-------------------------------------------|
| `composite-score`  | The composite health score (0.00 – 1.00)  |
| `json-report`      | Path to the generated JSON report         |
| `markdown-report`  | Path to the generated Markdown report     |

### Scheduled Weekly Scan

```yaml
name: Weekly Health Report
on:
  schedule:
    - cron: '0 9 * * 1'  # Every Monday at 9am UTC

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - name: Run RepoRadar
        id: radar
        uses: rogueslasher/repo-radar@v1
        with:
          github-token: ${{ secrets.GITHUB_TOKEN }}

      - name: Print Score
        run: echo "Health score is ${{ steps.radar.outputs.composite-score }}"

      - name: Upload Report
        uses: actions/upload-artifact@v4
        with:
          name: reporadar-report
          path: ./reports/
```

### Scan a Different Repository

```yaml
      - name: Scan FastAPI
        uses: rogueslasher/repo-radar@v1
        with:
          repo: 'fastapi/fastapi'
          github-token: ${{ secrets.GITHUB_TOKEN }}
```

## Architecture

RepoRadar uses a modular scanner architecture where each dimension is evaluated independently. The Scorer then aggregates the results, handling dynamic weight redistribution (e.g., if a repo has no K8s files, that dimension is skipped and its weight is proportionally distributed to other dimensions). Finally, the Renderer outputs the results.

```mermaid
graph TD
    subgraph Scanners
        D[Docs]
        R[Releases]
        I[Issues]
        C[CI]
        Com[Community]
        K[K8s / Helm]
    end

    CLI[CLI main.py] --> D
    CLI --> R
    CLI --> I
    CLI --> C
    CLI --> Com
    CLI --> K
    
    D --> Scorer
    R --> Scorer
    I --> Scorer
    C --> Scorer
    Com --> Scorer
    K --> Scorer
    
    Scorer --> Renderer
    Renderer --> JSON(JSON Report)
    Renderer --> MD(Markdown Report)
```

## Dimension Reference

| Dimension | Checks Performed | Scoring Logic |
| :--- | :--- | :--- |
| **Documentation** (`docs.py`) | Freshness (days since last README update) and Completeness (word count & required headings like Install/Usage). | Weighted combination of recency (no updates > 180 days penalized) and length (>200 words). |
| **Releases** (`releases.py`) | Gap between releases, staleness of latest release, and presence of changelog text in release bodies. | Penalizes long gaps (>90 days), stale releases, and missing changelogs. |
| **Issue Health** (`issues.py`) | Issue close ratio (closed/total) and average age of open issues. Flags stale issues. | 60% based on close ratio, 40% based on lack of stale issues (>180 days). |
| **CI Coverage** (`ci.py`) | Presence of `.github/workflows/` and pass/fail rate of the latest runs of those workflows. | 40% for presence of workflows, 60% based on the pass rate of recent runs. |
| **Community** (`community.py`) | Presence of `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, templates. Checks for Discussions/Wiki. | 80% for standard community files, 20% bonus for enabling Discussions or Wiki. |
| **K8s/Helm** (`k8s.py`) | Finds `helm/`, `charts/`, `deploy/`. Compares `Chart.yaml` `appVersion` and manifest images against GitHub release tag. | **1.0** if all tags match release. Decreases based on drift magnitude. If no K8s files, dimension skipped. |

## Examples

Check the `examples/` directory for full output reports from real-world repositories:
- `kubernetes-kubernetes.md`: Large, mature repository.
- `fastapi-fastapi.md`: Well-maintained Python framework.
- `argoproj-argo-cd.md`: Shows community flags and issue health insights.
