"""Read-only local LOG trade outlier report. Inputs are explicit private snapshots.
Prints derived same-position rank gaps only, never writes prices or provider boards.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
from statistics import median

OFF = {"QB", "RB", "WR", "TE"}
POSITIONS = OFF | {"DL", "LB", "DB"}
SOURCE_LINKS = {
    "FantasyCalc": "https://fantasycalc.com/dynasty-rankings",
    "Stats Guy": "https://statsguyfantasy.com/",
    "Dynasty Dealer": "https://www.dynastydealer.com/dynasty-rankings",
}


def read(path):
    return json.loads(path.read_text())


def stamp(txt):
    d = datetime.fromisoformat(txt)
    if d.tzinfo is None:
        raise ValueError("Every timestamp must specify UTC or its offset")
    return d


def fresh(value, as_of, max_days):
    hours = (as_of - stamp(value)).total_seconds() / 3600
    if not 0 <= hours <= max_days * 24:
        raise ValueError(f"Stale or future source timestamp: {value}")
    return value


def clean_id(value):
    v = str(value or "")
    return v if re.fullmatch(r"[1-9][0-9]{0,11}", v) else None


def unique(rows, metric):
    counts, index = Counter(), {}
    for row in rows:
        pid = clean_id(row.get("id"))
        if pid is None:
            continue
        counts[pid] += 1
        v = row.get(metric)
        if row.get("position") in POSITIONS and type(v) in (int, float) and isfinite(v) and v > 0:
            index[pid] = row
    duplicate = {i for i, n in counts.items() if n > 1}
    return {i: row for i, row in index.items() if i not in duplicate}, duplicate


def ranks(rows, field):
    grouped = defaultdict(list)
    for pid, row in rows.items():
        grouped[row[field]].append(pid)
    out, offset = {}, 0
    for score in sorted(grouped, reverse=True):
        group = grouped[score]
        mid = offset + (1 + len(group)) / 2
        out.update(dict.fromkeys(group, mid))
        offset += len(group)
    return out


def classify(ds):
    for sign in (1, -1):
        if sum(sign*d >= 25 for d in ds) >= 2 and all(sign*d > -15 for d in ds):
            return "consensus-high" if sign == 1 else "consensus-low"
    if any(abs(d) >= 25 for d in ds):
        return "watch-only"
    return None


def build(log, providers):
    evidence, counts = defaultdict(dict), {}
    for provider, (board, duplicate) in providers.items():
        pairs, conflicts = defaultdict(dict), []
        for pid in sorted(log.keys() & board.keys()):
            left, right = log[pid], board[pid]
            if left["position"] == right["position"]:
                pairs[left["position"]][pid] = (left, right)
            else:
                conflicts.append(pid)
        counts[provider] = {"eligible_rows":len(board), "duplicate_ids":sorted(duplicate),
                            "position_conflict_ids":conflicts, "matched_by_position":{}}
        for pos, p in sorted(pairs.items()):
            n = len(p)
            counts[provider]["matched_by_position"][pos] = n
            if n < 8:
                continue
            rlog = ranks({i:a for i,(a,_) in p.items()},"fv")
            rmarket = ranks({i:b for i,(_,b) in p.items()},"value")
            for i in sorted(p):
                evidence[i][provider] = {"shared_n":n, "log_pair_rank":rlog[i],
                    "source_pair_rank":rmarket[i], "residual_pp":100*(rmarket[i]-rlog[i])/(n-1)}
    log_ranks = {}
    for pos in POSITIONS:
        log_ranks.update(ranks({i:r for i,r in log.items() if r["position"] == pos}, "fv"))
    rows = []
    for i, src in evidence.items():
        deviations = [r["residual_pp"] for r in src.values()]
        status = classify(deviations)
        if status:
            rows.append(dict(log[i], id=i, scope_position_rank=log_ranks[i], classification=status,
                             sources=src, median_residual_pp=round(median(deviations),2)))
    rows.sort(key=lambda r:(not r["classification"].startswith("consensus"),-abs(r["median_residual_pp"]),r["id"]))
    return {"comparable_players":len(evidence), "providers":counts, "cases":rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("quotes", "fantasycalc", "statsguy", "dealer-dir", "roles"):
        p.add_argument("--"+k, required=k!="roles", type=Path)
    p.add_argument("--fantasycalc-captured-at",required=True)
    p.add_argument("--fantasycalc-format",required=True,choices=["12team-superflex-half-ppr"])
    p.add_argument("--as-of",required=True)
    p.add_argument("--max-provider-days",type=int,default=7,choices=range(1,15))
    p.add_argument("--scope",choices=["all","rostered"],default="all")
    a = p.parse_args()
    as_of, quote = stamp(a.as_of), read(a.quotes)
    if quote.get("trade_quote_schema") != 1 or stamp(quote["as_of"]) != as_of:
        p.error("Use checked browser output captured at this exact --as-of")
    def recent(value):
        return fresh(value,as_of,a.max_provider_days)
    fc = read(a.fantasycalc)
    stats = read(a.statsguy)
    settings = {"format":"sf_dynasty", "tep":"std", "passTd":"4pt", "idp":"std", "idpScoring":"balanced"}
    if any(stats.get(k) != v for k,v in settings.items()) or stats.get("offset") != 0 or stats.get("total") != len(stats["rankings"]):
        p.error("Unexpected Stats Guy format, settings, or truncation")
    if not isinstance(fc,list) or len(fc) < 200:
        p.error("Unexpected FantasyCalc format or truncation")
    dealer = [read(a.dealer_dir / f"dealer-{pos}.json") for pos in sorted(OFF)]
    for pos, block in zip(sorted(OFF),dealer):
        if (block.get("format") != "Superflex" or block.get("position") != pos
                or len(block["rows"]) != 50 or any(r["position"] != pos for r in block["rows"])):
            p.error(f"Unexpected Dynasty Dealer format or preview length for {pos}")
    manifest = {
        "FantasyCalc":{"capture_time":recent(a.fantasycalc_captured_at),"format_attested":a.fantasycalc_format},
        "Stats Guy":{"source_as_of":recent(stats["asOf"]),"idp_source_as_of":recent(stats["idpAsOf"]),"format":settings},
        "Dynasty Dealer":{"source_as_of_by_position":{d["position"]:recent(d["values_updated_at"]) for d in dealer},
                          "format":"Superflex positional preview: top 50 each; no IDP"},
    }
    provider = {
        "FantasyCalc":unique(({"id":r["player"].get("sleeperId"), "position":r["player"]["position"],
                              "value":r["value"]} for r in fc if r["player"]["position"] in OFF),"value"),
        "Stats Guy":unique(stats["rankings"],"value"),
        "Dynasty Dealer":unique((r for d in dealer for r in d["rows"]),"value"),
    }
    source_rows = quote["rows"]
    rows, duplicate = unique(source_rows,"fv")
    if a.scope == "rostered":
        rows = {k:r for k,r in rows.items() if r["rostered"]}
    report = build(rows,provider)
    roles = {}
    if a.roles:
        doc = read(a.roles)
        if doc.get("schema") != 1:
            p.error("Unexpected exact-ID role-receipt schema")
        roles, _ = unique((dict(r, fv=r.get("fv",1)) for r in doc["rows"]), "fv")
        for case in report["cases"]:
            role = roles.get(case["id"])
            if role and role["position"] == case["position"] and stamp(role["captured_at"]) <= as_of:
                case["verified_role_receipt"] = {k:role[k] for k in ("through_week","summary","captured_at")}
    report.update({"schema":1,"scope":a.scope,"as_of":a.as_of,"quotes_sha256":quote["sha256"],
        "local_quote_rows":len(source_rows),"stable_ids_in_scope":len(rows),"duplicate_log_ids":sorted(duplicate),
        "source_manifest":{k:dict(info, official_url=SOURCE_LINKS[k]) for k,info in manifest.items()},
        "source_snapshot_hashes":{str(file.name):hashlib.sha256(file.read_bytes()).hexdigest()
            for file in [a.fantasycalc,a.statsguy]+[a.dealer_dir/f"dealer-{pos}.json" for pos in sorted(OFF)]},
        "notes":["Positive residual means LOG values the player higher by rank on that source's matched cohort.",
                 "Consensus requires 2 sources each >=25 pp in the same direction, with no opposition >=15 pp.",
                 "A provider-position requires 8 exact-ID and same-position matches. Ties use midranks.",
                 "Different sources and league formats are not independent evidence or exact LOG equivalents.",
                 "Market disagreement alone does not justify changing FV. Single-source IDP remains watch only."]})
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))

if __name__ == "__main__":
    main()
