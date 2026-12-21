#!/usr/bin/env python3
"""
snapshot_values.py

Captures a timestamped snapshot of every player's computed Trade Desk value
using the CURRENT valuation constants/data embedded in index.html.

IMPORTANT: index.html is the valuation source of truth today. This script
intentionally parses POSITION_WEIGHT, AGE_CURVE, ROLE_MULT, PROD_MULT_DATA,
NO_REAL_PRODUCTION_HISTORY, PLAYER_DB, QB_POST_PEAK_FLOOR, and
LB_POST_PEAK_DECAY_POWER from that file before applying a Python port of the
live productionMultiplier()/ageMultiplier()/playerValue() math.

A repository regression check compares this Python port against the live JS
functions for every PLAYER_DB row so formula drift is caught before a snapshot
is trusted.

Usage:
    python3 scripts/validation/snapshot_values.py
    python3 scripts/validation/snapshot_values.py path/to/index.html
    python3 scripts/validation/snapshot_values.py --selftest

Output:
    scripts/value_snapshots/<YYYY-MM-DD_HHMMSS>.json
"""

import json
import math
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path


def extract_object_body(content, const_name):
    """Read a generated JS object literal, ignoring braces and quotes in comments."""
    marker = f"const {const_name} = {{"
    start = content.find(marker)
    if start < 0:
        raise RuntimeError(f"Could not find {marker!r} in index.html")
    brace = start + len(marker) - 1
    depth = 1
    quote = None
    escaped = False
    i = body_start = brace + 1
    chunks = []
    while i < len(content):
        ch = content[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
        elif content.startswith("//", i) or content.startswith("/*", i):
            # The remaining consumers use simple regexes on these generated
            # data tables, so remove comments instead of parsing quoted
            # examples from them as data.
            chunks.extend((content[body_start:i], " "))
            if content.startswith("//", i):
                end = content.find("\n", i + 2)
                if end < 0:
                    break
                i = end
            else:
                end = content.find("*/", i + 2)
                if end < 0:
                    break
                i = end + 2
            body_start = i
            continue
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                chunks.append(content[body_start:i])
                return "".join(chunks)
        i += 1
    raise RuntimeError(f"Unterminated object for {const_name}")

def extract_scalar(content, const_name):
    m = re.search(rf"const\s+{re.escape(const_name)}\s*=\s*([0-9.]+)\s*;", content)
    if not m:
        raise RuntimeError(f"Could not find scalar const {const_name}")
    return float(m.group(1))


def parse_simple_numeric_object(body):
    pairs = re.findall(r"(?:'([^']+)'|\b([A-Za-z][A-Za-z0-9_-]*))\s*:\s*([0-9.]+)", body)
    out = {}
    for quoted, bare, value in pairs:
        out[quoted or bare] = float(value)
    return out


def parse_simple_string_object(body):
    pairs = re.findall(
        r'(?:\'([^\']+)\'|"([^"]+)")\s*:\s*(?:\'([^\']*)\'|"([^"]*)")',
        body,
    )
    out = {}
    for key_single, key_double, value_single, value_double in pairs:
        out[key_single or key_double] = value_single or value_double
    return out


def load_from_html(html_path):
    content = Path(html_path).read_text(encoding="utf-8")

    player_body = extract_object_body(content, "PLAYER_DB")
    player_pattern = re.compile(
        r"'([^']+)'\s*:\s*\{\s*pos:'([A-Z]+)'\s*,\s*age:(\d+)\s*,\s*role:'([^']+)'"
    )
    player_db = {
        key: {"pos": pos, "age": int(age), "role": role}
        for key, pos, age, role in player_pattern.findall(player_body)
    }
    if not player_db:
        raise RuntimeError("PLAYER_DB parsed as empty")

    prod_mult = parse_simple_numeric_object(extract_object_body(content, "PROD_MULT_DATA"))
    no_history = set(re.findall(r"'([^']+)'\s*:\s*1\b", extract_object_body(content, "NO_REAL_PRODUCTION_HISTORY")))
    position_weight = parse_simple_numeric_object(extract_object_body(content, "POSITION_WEIGHT"))
    role_mult = parse_simple_numeric_object(extract_object_body(content, "ROLE_MULT"))
    cal22_keys = set(re.findall(r"'([^']+)'\s*:\s*1\b",
        extract_object_body(content, "CAL22_LEGACY_MONOTONE_KEYS"))) if "const CAL22_LEGACY_MONOTONE_KEYS = {" in content else set()
    rb_birth_date_data = parse_simple_string_object(
        extract_object_body(content, "RB_BIRTH_DATE_DATA")
    )

    age_curve_body = extract_object_body(content, "AGE_CURVE")
    age_curve_pattern = re.compile(
        r"([A-Z]+)\s*:\s*\{\s*peakStart\s*:\s*(\d+)\s*,\s*peakEnd\s*:\s*(\d+)\s*,\s*floor\s*:\s*(\d+)\s*\}"
    )
    age_curve = {
        pos: {"peakStart": int(start), "peakEnd": int(end), "floor": int(floor)}
        for pos, start, end, floor in age_curve_pattern.findall(age_curve_body)
    }
    if not age_curve:
        raise RuntimeError("AGE_CURVE parsed as empty")

    cal26_overrides = (
        parse_simple_numeric_object(extract_object_body(content, "CAL26_FV_OWNER_ANCHORS"))
        if "const CAL26_FV_OWNER_ANCHORS = {" in content else {}
    )
    priors_enabled = "const LOG_NUMERIC_CARRYFORWARDS_V1 = {" in content
    carryforwards = json.loads("{" + extract_object_body(content, "LOG_NUMERIC_CARRYFORWARDS_V1") + "}") if priors_enabled else {}
    successors = json.loads("{" + extract_object_body(content, "LOG_NUMERIC_PRIOR_SUCCESSORS_V1") + "}") if priors_enabled else {}
    migration_date = re.search(r"const LOG_NUMERIC_PRIORS_AS_OF = '([^']+)';", content) if priors_enabled else None
    if priors_enabled and not migration_date:
        raise RuntimeError("Numeric carryforwards require a dated migration baseline")
    verified_date = re.search(r"const LOG_NON_RB_FV_AS_OF = '([0-9-]+)';", content)
    if "const LOG_VERIFIED_NON_RB_DOB =" in content and not verified_date:
        raise RuntimeError("Verified non-RB DOB table requires an explicit age vintage")
    return {
        "non_rb_fv_as_of": date.fromisoformat(verified_date.group(1)) if verified_date else None,
        "numeric_priors_enabled": priors_enabled,
        "numeric_price_carryforwards": carryforwards,
        "numeric_price_successors": successors,
        "numeric_priors_as_of": migration_date.group(1) if migration_date else None,
        "cal26_fv_owner_anchors": cal26_overrides,
        "player_db": player_db,
        "prod_mult": prod_mult,
        "no_real_history": no_history,
        "position_weight": position_weight,
        "role_mult": role_mult,
        "cal22_keys": cal22_keys,
        "rb_birth_date_data": rb_birth_date_data,
        "verified_non_rb_dob": (
            json.loads("{" + extract_object_body(content, "LOG_VERIFIED_NON_RB_DOB") + "}")
            if "const LOG_VERIFIED_NON_RB_DOB =" in content else {}
        ),
        "age_curve": age_curve,
        "qb_post_peak_floor": extract_scalar(content, "QB_POST_PEAK_FLOOR"),
        "lb_post_peak_decay_power": extract_scalar(content, "LB_POST_PEAK_DECAY_POWER"),
    }


def production_multiplier(key, role, prod_mult_data, no_real_history, role_mult, cal22_keys=None):
    role_estimate = role_mult.get(role, 1.0)
    if key in prod_mult_data:
        real = prod_mult_data[key]
        if role == "Elite" and real < 0.65:
            return 0.65, real
        if (role == "Speculative" and key in (cal22_keys or ()) and real >= 0.15
                and real < role_estimate and key in no_real_history):
            return role_estimate, real
        if real <= 0.15 and role_estimate > real and key in no_real_history:
            return role_estimate, real
        return real, real
    return role_estimate, None


def age_multiplier(pos, age, role, real_production, raw_production, cfg):
    age_curve = cfg["age_curve"]
    c = age_curve.get(pos, age_curve["WR"])

    if pos == "K":
        return 0.5

    if age <= c["peakEnd"]:
        if isinstance(real_production, (int, float)):
            lo, hi = 0.15, 1.55
            ratio = max(0.0, min(1.0, (real_production - lo) / (hi - lo)))
            pre_floor = 0.55 + ratio * (0.98 - 0.55)
        else:
            pre_floor = 0.725 if role == "Elite" else 0.55

        denom = c["peakStart"] - 21
        t = max(0.0, (age - 21) / denom) if denom else 0.0
        pre_floor_base = pre_floor + t * (1.0 - pre_floor)
        base = pre_floor_base if age <= c["peakStart"] else 1.0

        if (
            pos == "RB"
            and role in {"Elite", "CarryforwardRBPolicy"}
            and age <= 25
            and isinstance(raw_production, (int, float))
            and raw_production >= 0.65
        ):
            years_of_upside = min(4, max(0, c["peakEnd"] - age))
            youth_bonus = 0.384 * math.sqrt(years_of_upside)
            flat_base = 0.725 if age <= c["peakStart"] else 1.0
            return min(1.5, flat_base + youth_bonus)
        return base

    decline_span = c["floor"] - c["peakEnd"]
    t = max(0.0, min(1.0, (age - c["peakEnd"]) / decline_span)) if decline_span else 1.0

    if pos == "QB":
        qb_floor = cfg["qb_post_peak_floor"]
        return max(qb_floor, 1.0 - t * (1.0 - qb_floor))
    if pos == "LB":
        power = cfg["lb_post_peak_decay_power"]
        return max(0.62, 1.0 - 0.38 * math.pow(t, power))
    return max(0.62, 1.0 - t * 0.38)


def normalize_lookup_name(name):
    s = str(name or "").strip().lower()
    s = re.sub(r"[.'’\-]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def fractional_age_from_birth_date(birth_date, fallback_age, as_of=None):
    if not isinstance(birth_date, str):
        return fallback_age
    try:
        dob = date.fromisoformat(birth_date[:10])
    except ValueError:
        return fallback_age

    if as_of is None:
        as_of = datetime.now(timezone.utc).date()

    def birthday_in_year(year):
        try:
            return date(year, dob.month, dob.day)
        except ValueError:
            if dob.month == 2 and dob.day == 29:
                return date(year, 2, 28)
            raise

    birthday_year = as_of.year
    last_birthday = birthday_in_year(birthday_year)
    if as_of < last_birthday:
        birthday_year -= 1
        last_birthday = birthday_in_year(birthday_year)

    next_birthday = birthday_in_year(birthday_year + 1)
    span = (next_birthday - last_birthday).days
    if span <= 0:
        return fallback_age

    age = (birthday_year - dob.year) + (as_of - last_birthday).days / span
    return age if 18 <= age <= 45 else fallback_age


def rb_monotone_age_anchor(age, role, real_production, raw_production, cfg):
    anchor = age_multiplier(
        "RB", age, role, real_production, raw_production, cfg
    )
    qualifies_elite_youth = (
        role in {"Elite", "CarryforwardRBPolicy"}
        and isinstance(raw_production, (int, float))
        and raw_production >= 0.65
    )
    if qualifies_elite_youth and age in (23, 24):
        a23 = age_multiplier(
            "RB", 23, role, real_production, raw_production, cfg
        )
        a24 = age_multiplier(
            "RB", 24, role, real_production, raw_production, cfg
        )
        return (a23 + a24) / 2.0
    return anchor


def rb_continuous_age_multiplier(
    age, role, real_production, raw_production, cfg
):
    if not isinstance(age, (int, float)) or not math.isfinite(age):
        return age_multiplier(
            "RB", age, role, real_production, raw_production, cfg
        )

    lo = math.floor(age)
    hi = math.ceil(age)
    if lo == hi:
        return rb_monotone_age_anchor(
            lo, role, real_production, raw_production, cfg
        )

    a0 = rb_monotone_age_anchor(
        lo, role, real_production, raw_production, cfg
    )
    a1 = rb_monotone_age_anchor(
        hi, role, real_production, raw_production, cfg
    )
    t = age - lo
    return a0 + t * (a1 - a0)


def effective_age_multiplier(
    pos,
    age,
    role,
    key,
    real_production,
    raw_production,
    cfg,
    as_of=None,
):
    if pos != "RB":
        baseline = age_multiplier(
            pos, age, role, real_production, raw_production, cfg
        )
        norm_key = normalize_lookup_name(key)
        evidence = cfg.get("verified_non_rb_dob", {}).get(norm_key)
        row = cfg["player_db"].get(norm_key)
        if (not evidence or not row or row["pos"] != pos or row["age"] != age or
                (row["role"] != role and role != "CanonicalRoleNeutral")):
            return baseline
        player_id, dob, verified_pos = evidence
        if (verified_pos != pos or
                (row.get("fv_age_sleeper_id") and str(row["fv_age_sleeper_id"]) != player_id) or
                (row.get("birth_date") and row["birth_date"] != dob) or
                not isinstance(dob, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dob)):
            return baseline
        precise = fractional_age_from_birth_date(dob, -1, as_of or cfg.get("non_rb_fv_as_of"))
        if not math.isfinite(precise) or not 18 <= precise <= 45:
            return baseline
        x = max(18, precise - .5)
        lo, hi = math.floor(x), math.ceil(x)
        a0 = age_multiplier(pos, lo, role, real_production, raw_production, cfg)
        if lo == hi:
            return a0
        a1 = age_multiplier(pos, hi, role, real_production, raw_production, cfg)
        return a0 + (x - lo) * (a1 - a0)

    norm_key = normalize_lookup_name(key)
    birth_date = cfg["rb_birth_date_data"].get(norm_key)
    if not birth_date:
        return age_multiplier(
            pos, age, role, real_production, raw_production, cfg
        )

    fractional_age = fractional_age_from_birth_date(
        birth_date, age, as_of=as_of
    )
    return rb_continuous_age_multiplier(
        fractional_age, role, real_production, raw_production, cfg
    )


def _numeric_prior_retired(prior, proof, pos, raw, cfg, as_of=None):
    if (not prior or not proof or not re.fullmatch(r"[1-9][0-9]{0,11}", str(prior.get("id") or ""))
        or str(proof.get("id")) != str(prior.get("id")) or proof.get("pos") != pos
        or prior.get("pos") != pos or proof.get("observedRaw") != raw
        or isinstance(proof.get("observedRaw"), bool) or isinstance(raw, bool)
        or not isinstance(raw, (int, float)) or not math.isfinite(raw) or not .15 <= raw <= 1.55
        or not re.fullmatch(r"[0-9a-f]{64}", str(proof.get("receipt") or ""))):
        return False
    try:
        stamp = proof.get("reviewedAt")
        instant = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if instant.strftime("%Y-%m-%dT%H:%M:%SZ") != stamp:
            return False
        original = datetime.strptime(cfg["numeric_priors_as_of"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, KeyError):
        return False
    return original < instant <= (as_of or datetime.now(timezone.utc))


def quote_price_inputs(key, pos, age, role, cfg, source_sleeper_id=None, as_of=None):
    """Canonical FV separates stored numeric price inputs from display labels."""
    row = cfg["player_db"].get(key)
    if (not cfg.get("numeric_priors_enabled") or row is None or row["pos"] != pos
        or row["age"] != age or row["role"] != role):
        rm, raw = production_multiplier(key, role, cfg["prod_mult"], cfg["no_real_history"],
                                        cfg["role_mult"], cfg.get("cal22_keys", set()))
        return rm, raw, role
    raw = cfg["prod_mult"].get(key)
    prior = cfg["numeric_price_carryforwards"].get(key)
    explicit = str(source_sleeper_id) if source_sleeper_id is not None else None
    row_id = str(row["fv_age_sleeper_id"]) if row.get("fv_age_sleeper_id") is not None else None
    identity = explicit or row_id
    valid = bool(prior and prior["pos"] == pos and (identity is None or str(prior.get("id")) == identity))
    apply = valid and not _numeric_prior_retired(prior, cfg["numeric_price_successors"].get(key),
                                                 pos, raw, cfg, as_of)
    measured = max(.15, raw) if isinstance(raw, (float, int)) and not isinstance(raw, bool) and math.isfinite(raw) else .15
    rm = max(measured, prior["carry"]) if apply and prior["carry"] is not None else measured
    curve_role = "CarryforwardRBPolicy" if apply and prior["youth"] else "CanonicalRoleNeutral"
    return rm, raw, curve_role


def compute_all_values(cfg):
    results = {}
    for key, info in cfg["player_db"].items():
        pos, age, role = info["pos"], info["age"], info["role"]
        rm, raw_rm, curve_role = quote_price_inputs(key, pos, age, role, cfg)
        am = effective_age_multiplier(
            pos, age, curve_role, key, rm, raw_rm, cfg
        )
        pw = cfg["position_weight"].get(pos, 1.0)
        # JavaScript Math.round() rounds positive .5 ties upward; Python's
        # built-in round() uses bankers rounding. Trade Desk values are
        # positive, so floor(x + 0.5) reproduces the live JS exactly.
        value = math.floor(100 * pw * am * rm * 55 + 0.5)
        anchor = cfg.get("cal26_fv_owner_anchors", {}).get(key)
        if anchor is not None:
            if int(anchor) != anchor or anchor <= 0:
                raise AssertionError("INVALID_OWNER_FV_ANCHOR_" + key)
            value = int(anchor)
        results[key] = {
            "pos": pos,
            "age": age,
            "role": role,
            "value": value,
            "age_mult": round(am, 6),
            "prod_mult": round(rm, 6),
            "has_real_prod_data": raw_rm is not None,
            "no_real_production_history": key in cfg["no_real_history"],
        }
    return results


def run_selftest(html_path="index.html"):
    # Comment punctuation cannot swallow the closing brace, and feature code
    # after the literal cannot be mistaken for part of the price table.
    literal = """const FIXTURE = {
      // can't count this } or 'ghost': 900
      'primary': {"annotation": "a } and // and /* inside a string", "n": 1},
      /* don't count braces or the example 'other': 700 { */
      'second': 2,
    };
    const LATER = { 'unrelated': 99 };
    """
    body = extract_object_body(literal, "FIXTURE")
    assert '"annotation": "a } and // and /* inside a string"' in body
    assert "'second': 2" in body
    assert all(key not in body for key in ("ghost", "other", "unrelated"))

    cfg = load_from_html(html_path)

    # Regression checks for the exact live constants that previously drifted.
    assert cfg["position_weight"]["DL"] == 0.93
    assert cfg["position_weight"]["LB"] == 1.12
    assert cfg["position_weight"]["DB"] == 0.87
    assert cfg["lb_post_peak_decay_power"] == 0.5
    assert len(cfg["rb_birth_date_data"]) >= 85

    # Production-floor rescue must be lineage-gated.
    test_cfg = dict(cfg)
    test_cfg["prod_mult"] = {"with history": 0.15, "without history": 0.15}
    test_cfg["no_real_history"] = {"without history"}
    rm_with, _ = production_multiplier("with history", "Depth", test_cfg["prod_mult"], test_cfg["no_real_history"], cfg["role_mult"])
    rm_without, _ = production_multiplier("without history", "Depth", test_cfg["prod_mult"], test_cfg["no_real_history"], cfg["role_mult"])
    assert rm_with == 0.15, rm_with
    assert rm_without == cfg["role_mult"]["Depth"], rm_without

    values = compute_all_values(cfg)
    assert len(values) == len(cfg["player_db"])
    print(f"snapshot_values self-test passed ({len(values)} PLAYER_DB rows).")


def main():
    args = [a for a in sys.argv[1:] if a != "--selftest"]
    html_path = args[0] if args else "index.html"

    if not Path(html_path).exists():
        print(
            f"ERROR: {html_path} not found. Run this from the repo root, "
            "or pass the path explicitly: python3 scripts/validation/snapshot_values.py path/to/index.html"
        )
        sys.exit(1)

    if "--selftest" in sys.argv:
        run_selftest(html_path)
        return

    cfg = load_from_html(html_path)
    values = compute_all_values(cfg)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    out_dir = Path("scripts/value_snapshots")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{timestamp}.json"

    snapshot = {
        "timestamp_utc": timestamp,
        "source_html": str(html_path),
        "player_count": len(values),
        "values": values,
    }
    out_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    print(f"Snapshot saved: {out_path} ({len(values)} players)")
    print("Run this again after your next rebuild, then use scripts/validation/diff_snapshots.py to compare.")


if __name__ == "__main__":
    main()
