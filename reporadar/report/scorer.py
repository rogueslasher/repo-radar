"""
Scorer — Weighted composite score calculation
───────────────────────────────────────────────
• If k8s dimension is skipped (score=None), its weight is redistributed
  proportionally across the remaining dimensions.
• Aggregates flags from all scanners.
"""

from reporadar.config import DEFAULT_WEIGHTS


def compute(dimension_results: dict[str, dict]) -> dict:
    """
    Parameters
    ----------
    dimension_results : dict
        ``{"docs": {"score": 0.82, "details": {...}, "flags": [...]}, ...}``

    Returns
    -------
    dict with keys: composite_score, dimensions, flags
    """
    weights = dict(DEFAULT_WEIGHTS)

    # ── Handle skipped dimensions (score is None) ────────────────────────────
    skipped = [
        dim for dim, res in dimension_results.items()
        if res.get("score") is None
    ]

    if skipped:
        total_skipped_weight = sum(weights.get(d, 0) for d in skipped)
        active_dims = [d for d in weights if d not in skipped]
        active_weight_sum = sum(weights[d] for d in active_dims)

        # Redistribute proportionally
        if active_weight_sum > 0:
            for d in active_dims:
                weights[d] += total_skipped_weight * (
                    weights[d] / active_weight_sum
                )

        for d in skipped:
            weights[d] = 0.0

    # ── Compute composite score ──────────────────────────────────────────────
    composite = 0.0
    for dim, w in weights.items():
        if w == 0:
            continue
        result = dimension_results.get(dim, {})
        score = result.get("score")
        if score is not None:
            composite += w * score

    composite = round(composite, 3)

    # ── Collect all flags ────────────────────────────────────────────────────
    all_flags: list[str] = []
    for dim_result in dimension_results.values():
        all_flags.extend(dim_result.get("flags", []))

    # ── Build output ─────────────────────────────────────────────────────────
    dimensions_out = {}
    for dim, result in dimension_results.items():
        dimensions_out[dim] = {
            "score": result.get("score"),
            "details": result.get("details", {}),
        }

    return {
        "composite_score": composite,
        "dimensions": dimensions_out,
        "flags": all_flags,
        "weights_used": {k: round(v, 3) for k, v in weights.items()},
    }
