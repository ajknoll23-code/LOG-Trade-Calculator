"""Re-express archived league market ordering in the exact committed FV scale.
Offline only. Does not fetch votes, promote player FVs, or overwrite any path.
"""
import argparse
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import sys

DYNAMIC = ("fundamental_value", "market_value", "market_minus_fundamental",
           "market_minus_fundamental_pct")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebase(source, canonical, builder):
    builder.validate_payload(source)
    if source.get("scale_recalibration") is not None:
        raise ValueError("Use the immutable original vote artifact, not a previous rebase")
    rows = source["players"]
    old = {key: {"pos": row["pos"], "value": row["fundamental_value"]}
           for key, row in rows.items()}
    n = len(rows)
    if sorted(row["market_rank"] for row in rows.values()) != list(range(1, n+1)):
        raise ValueError("Cannot recover unambiguous historical ordering from ranks")
    by_rank = sorted(rows.values(), key=lambda row: row["market_rank"])
    if any(a["market_rating"] < b["market_rating"] for a, b in zip(by_rank, by_rank[1:])):
        raise ValueError("Archived rank/rating order disagrees")
    ranks = {key: -row["market_rank"] for key, row in rows.items()}
    check = builder.quantile_calibrate(old, ranks)
    for key, before in rows.items():
        for field in DYNAMIC + ("market_rank", "market_percentile"):
            if check[key][field] != before[field]:
                raise ValueError(f"Archive quantile replay failed at {key} / {field}")
        after = canonical.get(key)
        if not after or after["pos"] != before["pos"] or type(after["value"]) is not int or after["value"] <= 0:
            raise ValueError(f"Canonical identity or FV mismatch at {key}")
    result = builder.quantile_calibrate(canonical, ranks)
    candidate = dict(source, players={
        key: dict(row, **{field: result[key][field] for field in DYNAMIC})
        for key, row in rows.items()
    })
    builder.validate_payload(candidate)
    return candidate, {
        "exact_historical_rows": n,
        "changed_fv_centers": sum(row["fundamental_value"] != result[key]["fundamental_value"]
                                  for key, row in rows.items()),
        "changed_market_quotes": sum(row["market_value"] != result[key]["market_value"]
                                     for key, row in rows.items()),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--as-of", required=True, type=date.fromisoformat)
    a = p.parse_args()
    repo, output = a.repo.resolve(), a.output.resolve()
    if output.is_relative_to(repo):
        p.error("Output must be outside the repository")
    for sub in ("market", "validation"):
        sys.path.insert(0, str(repo / "scripts" / sub))
    import build_market_value as builder
    import snapshot_values as fv
    source = json.loads(a.source.read_text())
    html = repo / "index.html"
    cfg = fv.load_from_html(html)
    if (cfg["non_rb_fv_as_of"] != a.as_of
            or a.as_of < datetime.fromisoformat(source["generated_at_utc"]).date()):
        p.error("As-of must equal embedded canonical FV vintage and not precede archived votes")
    candidate, audit = rebase(source, fv.compute_all_values(cfg), builder)
    candidate["scale_recalibration"] = {
        "method": "archived_exact_rank_requantile_to_committed_static_fv_v1",
        "archived_vote_artifact_sha256": sha(a.source),
        "archived_vote_generated_at_utc": source["generated_at_utc"],
        "canonical_index_sha256": sha(html),
        "canonical_fv_as_of": a.as_of.isoformat(),
        "new_votes": False,
        **audit,
    }
    with output.open("x", encoding="utf-8") as f:
        json.dump(candidate, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(candidate["scale_recalibration"], sort_keys=True))


if __name__ == "__main__":
    main()
