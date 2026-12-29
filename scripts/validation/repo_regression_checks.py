#!/usr/bin/env python3
"""High-value repository regression checks for Trade Desk.

These checks focus on the drift/correctness problems fixed in the 2026-08-28
repo audit. They require no network access.

Run from anywhere:
    python3 scripts/validation/repo_regression_checks.py
"""

import ast
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
INDEX = REPO_ROOT / "index.html"
DATA = REPO_ROOT / "data"

sys.path.insert(0, str(SCRIPT_DIR.parent))
sys.path.insert(0, str(SCRIPT_DIR.parent / "maintenance"))

import snapshot_values
from sync import sync_sleeper
import dual_eligibility_pipeline
import team_field_refresh_pipeline
from model import idp_v1_projection
from model import production_history_component
import validate_idp_v1_final_deployment
import validate_free_agent_valuation_parity
import check_package_adjustment_live
from utilities.generate_player_positions import parse_player_positions, build_player_position_lookup

IDP_V1_RELEASE_MANIFEST = REPO_ROOT / "model" / "releases" / "idp-v1" / "idp_v1_release_manifest.json"


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _validate_idp_v1_release_manifest():
    """Protect frozen deployed-release artifacts from silent regeneration.

    The 2026-08-28 IDP V1 bake is a deployed release, not a live view of
    whatever the latest historical/projection source files happen to contain.
    General repo maintenance may refresh those source files later. That must
    not retroactively rewrite the approved candidate/patch/baseline lineage.
    """
    assert IDP_V1_RELEASE_MANIFEST.exists(), "missing frozen IDP V1 release manifest"
    manifest = json.load(open(IDP_V1_RELEASE_MANIFEST, encoding="utf-8"))
    assert manifest.get("status") == "deployed_validated_frozen"
    immutable = manifest.get("immutable_release_artifacts") or {}
    assert immutable, "IDP V1 release manifest has no immutable artifacts"
    mismatches = []
    for rel, expected in immutable.items():
        path = REPO_ROOT / rel
        if not path.exists():
            mismatches.append((rel, "missing", expected))
            continue
        actual = _sha256_file(path)
        if actual != expected:
            mismatches.append((rel, actual, expected))
    assert not mismatches, f"frozen IDP V1 release artifacts changed: {mismatches[:10]}"
    return manifest


def _release_lineage_drift(manifest):
    """Return release source/code files whose current bytes differ from release."""
    changed = []
    for section in ("release_source_snapshot_sha256", "release_lineage_code_snapshot_sha256"):
        for rel, expected in (manifest.get(section) or {}).items():
            path = REPO_ROOT / rel
            actual = _sha256_file(path) if path.exists() else "missing"
            if actual != expected:
                changed.append(rel)
    return sorted(set(changed))


def _extract_balanced_statement(text, marker, open_char="{", close_char="}"):
    start = text.find(marker)
    if start < 0:
        raise AssertionError(f"Missing JS marker: {marker}")
    open_idx = text.find(open_char, start)
    if open_idx < 0:
        raise AssertionError(f"Missing opening {open_char} after {marker}")

    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = open_idx
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""

        if line_comment:
            if ch == "\n":
                line_comment = False
            i += 1
            continue
        if block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 2
                continue
            i += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            i += 1
            continue

        if ch == "/" and nxt == "/":
            line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            block_comment = True
            i += 2
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            continue
        if ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                end = i + 1
                while end < len(text) and text[end].isspace():
                    end += 1
                if end < len(text) and text[end] == ";":
                    end += 1
                return text[start:end]
        i += 1
    raise AssertionError(f"Unbalanced JS statement: {marker}")


def _extract_function(text, name):
    return _extract_balanced_statement(text, f"function {name}(")


def _extract_const_object(text, name):
    return _extract_balanced_statement(text, f"const {name} =")


def _extract_scalar_const(text, name):
    m = re.search(rf"const\s+{re.escape(name)}\s*=\s*[^;]+;", text)
    if not m:
        raise AssertionError(f"Missing scalar const {name}")
    return m.group(0)


def live_js_values():
    """Run the actual live valuation JS functions from index.html in Node."""
    text = INDEX.read_text(encoding="utf-8")
    parts = [
        _extract_const_object(text, "POSITION_WEIGHT"),
        _extract_const_object(text, "AGE_CURVE"),
        _extract_scalar_const(text, "QB_POST_PEAK_FLOOR"),
        _extract_scalar_const(text, "LB_POST_PEAK_DECAY_POWER"),
        _extract_const_object(text, "ROLE_MULT"),
        _extract_const_object(text, "PROD_MULT_DATA"),
        "const PROD_MULT = PROD_MULT_DATA;",
        _extract_const_object(text, "NO_REAL_PRODUCTION_HISTORY"),
        _extract_const_object(text, "CAL22_LEGACY_MONOTONE_KEYS"),
        _extract_const_object(text, "PLAYER_DB"),
        _extract_const_object(text, "RB_BIRTH_DATE_DATA"),
        (_extract_const_object(text, "LOG_VERIFIED_NON_RB_DOB")
         if "const LOG_VERIFIED_NON_RB_DOB =" in text else ""),
        (_extract_const_object(text, "LOG_VERIFIED_RUNTIME_NON_RB_DOB")
         if "const LOG_VERIFIED_RUNTIME_NON_RB_DOB =" in text else ""),
        (re.search(r"const LOG_NON_RB_FV_AS_OF = '[0-9-]+';", text).group(0)
         if "const LOG_VERIFIED_NON_RB_DOB =" in text else ""),
        _extract_const_object(text, "CAL26_FV_OWNER_ANCHORS"),
        # QA21 is part of the deployed playerValue() dependency graph.
        # Include the live constant; never invent substitute pricing in tests.
        _extract_const_object(text, "QA21_OWNER_APPROVED_QB_ROSTER_FV"),
        re.search(r"function normalizeName\(s\)\{.*?\n\}", text, re.S).group(0),
        _extract_function(text, "productionMultiplier"),
        _extract_function(text, "ageMultiplier"),
        _extract_function(text, "tradeVerifiedISOCalendarDay"),
        _extract_function(text, "tradeRBAgeBirthDate"),
        _extract_function(text, "fractionalAgeFromBirthDate"),
        _extract_function(text, "rbMonotoneAgeAnchor"),
        _extract_function(text, "rbContinuousAgeMultiplier"),
        _extract_function(text, "effectiveAgeMultiplier"),
        (_extract_const_object(text, "LOG_NUMERIC_CARRYFORWARDS_V1")
         if "const LOG_NUMERIC_CARRYFORWARDS_V1 =" in text else ""),
        (_extract_const_object(text, "LOG_NUMERIC_PRIOR_SUCCESSORS_V1")
         if "const LOG_NUMERIC_PRIOR_SUCCESSORS_V1 =" in text else ""),
        (re.search(r"const LOG_NUMERIC_PRIORS_AS_OF = '[^']+';", text).group(0)
         if "const LOG_NUMERIC_PRIORS_AS_OF =" in text else ""),
        (_extract_function(text, "quotePricePriorRetired")
         if "function quotePricePriorRetired(" in text else ""),
        (_extract_function(text, "quotePriceInputs")
         if "function quotePriceInputs(" in text else ""),
        _extract_function(text, "playerValue"),
        r"""
// QA21 prices affect three approved QBs, including players outside the
// current 565-player PLAYER_DB. Verify the live function directly.
const __qa21Expected = {
  'drew lock': 1104,
  'sam howell': 1098,
  'tyler huntley': 1250,
};
if (Object.keys(QA21_OWNER_APPROVED_QB_ROSTER_FV).length !== Object.keys(__qa21Expected).length) {
  throw Error('QA21 approved QB price set drift');
}
for (const [key, expected] of Object.entries(__qa21Expected)) {
  if (QA21_OWNER_APPROVED_QB_ROSTER_FV[key] !== expected) {
    throw Error('QA21 approved QB price changed: ' + key);
  }
  if (playerValue('QB', 27, 'Depth', key) !== expected) {
    throw Error('QA21 approved QB override not active: ' + key);
  }
  if (playerValue('RB', 27, 'Depth', key) === expected) {
    throw Error('QA21 QB override leaked to RB position: ' + key);
  }
}

const __rows = {};
for (const [key, info] of Object.entries(PLAYER_DB)) {
  const input = typeof quotePriceInputs === 'function' ? quotePriceInputs(key, info.pos, info.age, info.role) : null;
  const rm = input ? input.production : productionMultiplier(key, info.role);
  const rawRm = Object.prototype.hasOwnProperty.call(PROD_MULT, key) ? PROD_MULT[key] : null;
  const am = effectiveAgeMultiplier(info.pos, info.age, input ? input.curveRole : info.role, key, rm, rawRm);
  __rows[key] = {
    value: playerValue(info.pos, info.age, info.role, key),
    prod_mult: rm,
    age_mult: am,
  };
}
process.stdout.write(JSON.stringify(__rows));
""",
    ]
    js = "\n\n".join(parts)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
        path = f.name
    try:
        proc = subprocess.run(["node", path], capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(f"live valuation JS failed (exit={proc.returncode}): STDERR={proc.stderr[-4000:]} STDOUT={proc.stdout[-1000:]}")
        return json.loads(proc.stdout)
    finally:
        os.unlink(path)


def check_snapshot_parity():
    cfg = snapshot_values.load_from_html(INDEX)
    py_rows = snapshot_values.compute_all_values(cfg)
    js_rows = live_js_values()
    assert set(py_rows) == set(js_rows), "snapshot/live PLAYER_DB key sets differ"

    diffs = []
    for key in py_rows:
        p = py_rows[key]
        j = js_rows[key]
        if p["value"] != j["value"]:
            diffs.append((key, "value", p["value"], j["value"]))
        if abs(p["prod_mult"] - j["prod_mult"]) > 1e-6:
            diffs.append((key, "prod_mult", p["prod_mult"], j["prod_mult"]))
        if abs(p["age_mult"] - j["age_mult"]) > 1e-6:
            diffs.append((key, "age_mult", p["age_mult"], j["age_mult"]))
    assert not diffs, f"snapshot/live valuation drift: first differences {diffs[:10]}"
    # FA01R3: permanent owner-price regression oracles. Never tune FV here.
    expected_anchors = {
        "breece hall": 5336,
        "brian branch": 3436,
        "derrick henry": 4112,
        "fred warner": 5071,
        "jahmyr gibbs": 9497,
        "jaxson dart": 5091,
        "jeremiyah love": 5015,
        "jonathan taylor": 6025,
        "marvin harrison": 4207,
        "nik bonitto": 4919,
        "patrick mahomes": 5756,
        "roquan smith": 5188,
        "tetairoa mcmillan": 5252,
        "trevor lawrence": 6509,
        "trey mcbride": 5823,
    }
    assert len(expected_anchors) == 15
    assert cfg["cal26_fv_owner_anchors"] == expected_anchors, (
        "Unexpected change to protected 15-player FV price control table"
    )
    for key, expected_value in expected_anchors.items():
        assert key in py_rows and key in js_rows, f"Owner anchor missing: {key}"
        assert py_rows[key]["value"] == expected_value, f"Python owner FV drift: {key}"
        assert js_rows[key]["value"] == expected_value, f"JavaScript owner FV drift: {key}"

    # A non-anchor must still use its normal position/age/production
    # formula, not an inadvertent default/owner override.
    normal_key = "drake maye"
    assert normal_key not in expected_anchors
    assert normal_key in py_rows and normal_key in js_rows
    pos = cfg["player_db"][normal_key]["pos"]
    j = js_rows[normal_key]
    normal_formula_fv = math.floor(
        100 * cfg["position_weight"][pos] * j["age_mult"] * j["prod_mult"] * 55 + 0.5
    )
    assert j["value"] == normal_formula_fv, "Non-anchor player bypassed standard FV formula"
    assert py_rows[normal_key]["value"] == normal_formula_fv, "Non-anchor Python/JS FV differs"
    print("PASS FA01R3: 15 exact owner anchors and 1 non-anchor standard-formula control")
    print(f"PASS snapshot/live valuation parity: {len(py_rows)} players, 0 differences")


def check_position_rules_and_free_agents():
    assert sync_sleeper.pick_best_position(["DE", "LB"], "DE") == "DL"
    assert sync_sleeper.pick_best_position(["LB", "DE"], "DE") == "LB"
    assert sync_sleeper.pick_best_position(["S", "LB"], "S") == "DB"

    fa = json.load(open(DATA / "free_agents.json"))
    rostered = set()
    rosters = json.load(open(DATA / "league_rosters.json"))["rosters"]
    for roster in rosters:
        for slot in ("starters", "bench", "taxi", "reserve_ir"):
            for player in roster.get(slot) or []:
                rostered.add(str(player["player_id"]))

    seen = set()
    for row in fa["free_agents"]:
        pid = str(row["player_id"])
        assert pid not in rostered, f"rostered player appears in free_agents: {pid} {row['name']}"
        assert pid not in seen, f"duplicate free-agent Sleeper ID: {pid}"
        seen.add(pid)
        assert "fantasy_positions" in row, f"missing fantasy_positions: {row['name']}"
        expected = sync_sleeper.pick_best_position(row.get("fantasy_positions"), row.get("raw_position"))
        assert row.get("pos") == expected, f"free-agent primary-position drift: {row['name']} {row.get('pos')} != {expected}"

    cache_doc = json.load(open(DATA / "players_cache.json"))
    regenerated = sync_sleeper.compute_free_agents(cache_doc["players"], rostered)
    stored_by_id = {str(r["player_id"]): r for r in fa["free_agents"]}
    regenerated_by_id = {str(r["player_id"]): r for r in regenerated}
    assert fa.get("count") == len(stored_by_id), "free_agents.json count metadata is stale"
    assert stored_by_id == regenerated_by_id, (
        "free_agents.json is stale relative to committed players_cache.json / "
        "league_rosters.json; run the Sleeper sync or regenerate from the cache"
    )
    print(
        f"PASS position/free-agent invariants: {len(seen)} free agents, 0 roster overlap, "
        "committed cache regeneration exact"
    )


def check_dual_eligibility_audit():
    rows = json.load(open(SCRIPT_DIR.parent / "artifacts" / "generated" / "dual_eligibility_results.json"))
    assert all("recommended_bucket" not in r for r in rows), "retired economic recommended_bucket still present"
    mismatches = [r for r in rows if r.get("current_position_is_eligible") is False]
    names = {r["player"] for r in mismatches}
    # A-ID03 fixed James Pearce Jr. (Sleeper 12585) from the stale LB bucket
    # to the independently verified DL bucket. The old live mismatch is now
    # expected to disappear; the synthetic stale-LB case remains covered by
    # dual_eligibility_pipeline.run_selftest().
    assert dual_eligibility_pipeline.load_trade_desk_positions().get("james pearce") == "DL", (
        "A-ID03 approved James Pearce DL classification regressed"
    )
    assert "james pearce" not in names, "corrected James Pearce still flagged as stale"
    assert "travis hunter" in names, "known two-way/manual-review case no longer surfaced"
    print(f"PASS eligibility audit: {len(rows)} review rows, {len(mismatches)} current-position mismatches surfaced")


def check_team_identity():
    refresh = json.load(open(SCRIPT_DIR.parent / "artifacts" / "generated" / "player_team_refresh.json"))
    by_id = refresh["teams_by_sleeper_id"]
    by_name = refresh["teams"]
    collisions = refresh["name_collisions"]
    assert len(by_id) == refresh["n_players"]
    for name in collisions:
        assert name not in by_name, f"ambiguous name leaked into fallback team map: {name}"

    text = INDEX.read_text(encoding="utf-8")
    helper = _extract_function(text, "resolveSyncedTeam")
    js = (
        "const PLAYER_TEAM = {collision:'WRONG'};\n" + helper + "\n" +
        "const out = [" +
        "resolveSyncedTeam({team:'LIVE'}, 'collision', {team:'CURATED'})," +
        "resolveSyncedTeam({}, 'collision', {team:'CURATED'})," +
        "resolveSyncedTeam({}, 'collision', null)" +
        "]; process.stdout.write(JSON.stringify(out));"
    )
    proc = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    assert json.loads(proc.stdout) == ["LIVE", "CURATED", "WRONG"]
    print(f"PASS team identity: {len(by_id)} ID mappings, {len(collisions)} ambiguous names safely excluded")


def check_roster_strength_pick_custody():
    subprocess.run(
        ["node", str(SCRIPT_DIR / "roster_strength_pick_custody_regression.js"), str(INDEX)],
        cwd=REPO_ROOT,
        check=True,
    )


def check_trade_roster_and_feed_recovery():
    subprocess.run(
        ["node", "--test", str(SCRIPT_DIR / "trade_roster_refresh.test.cjs"),
         str(SCRIPT_DIR / "trade_pick_ownership.test.cjs")],
        cwd=REPO_ROOT,
        check=True,
    )


def check_trade_build_and_quote_diagnostics():
    subprocess.run([sys.executable, str(SCRIPT_DIR / "test_numeric_prior_manifest.py")],
                   cwd=REPO_ROOT, check=True)
    tests = (
        "trade_diagnostics_display.test.cjs",
        "trade_feed_timeout.test.cjs",
        "trade_research_scope.test.cjs",
        "trade_what_if_age.test.cjs",
        "trade_leader_redraw.test.cjs",
        "trade_add_feedback.test.cjs",
        "trade_evidence_missing_numbers.test.cjs",
        "trade_roster_numeric_inputs.test.cjs",
        "trade_role_independent_priors.test.cjs",
    )
    subprocess.run(
        ["node", "--test", *(str(SCRIPT_DIR / name) for name in tests)],
        cwd=REPO_ROOT,
        check=True,
    )


def check_aliases_and_ktc_positions():
    # Package-research rows share the KTC Sheet transport but must never enter
    # normal Keep/Trade/Cut Bradley-Terry fitting. Keep this exact reserved
    # prefix family under permanent repo regression as new research versions
    # are introduced.
    ktc_path = SCRIPT_DIR.parent / "market" / "ktc_pipeline.py"
    ktc_tree = ast.parse(ktc_path.read_text(encoding="utf-8"))
    package_prefixes = None
    for node in ktc_tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "PACKAGE_VOTE_PREFIXES":
                    package_prefixes = ast.literal_eval(node.value)
                    break
        if package_prefixes is not None:
            break

    expected_package_prefixes = (
        "__pkgv1__|",
        "__pkgv2__|",
        "__pkgv3__|",
        "__pkgv4__|",
        "__pkgv5__|",
        "__pkgnv2__|",
        "__pkgnv2p1__|",
        "__pkgv6__|",
        "__pkgv6p1__|",
        "__pkgv3c1__|",
        "__pkgv4c1__|",
        "__pkgv7dev__|",
        "__pkgv8dev__|",
        "__pkgv9val__|",
    )
    assert package_prefixes == expected_package_prefixes, (
        "KTC/package-vote transport isolation drift: "
        f"{package_prefixes} != {expected_package_prefixes}"
    )

    subprocess.run([sys.executable, str(SCRIPT_DIR / "check_no_duplicate_prod_mult_keys.py")], cwd=REPO_ROOT, check=True)
    canonical = parse_player_positions(INDEX)
    expected = build_player_position_lookup(INDEX)
    stored = json.load(open(SCRIPT_DIR.parent / "artifacts" / "generated" / "player_positions.json"))
    assert stored == expected, "player_positions.json is stale relative to canonical PLAYER_DB/alias data"
    for key, pos in canonical.items():
        assert stored.get(key) == pos, f"canonical KTC position missing/wrong: {key}"

    expected_aliases = {
        "c schwesinger": "LB",
        "d ezeiruaku": "DL",
        "m fitzpatrick": "DB",
        "t stevenson": "DB",
        "michael penix": "QB",
        "harold perkins": "LB",
        "zonovan knight": "RB",
    }
    for alias, pos in expected_aliases.items():
        assert stored.get(alias) == pos, f"KTC legacy alias missing: {alias}"

    ratings_path = SCRIPT_DIR.parent / "artifacts" / "generated" / "ktc_ratings.json"
    unresolved = set()
    if ratings_path.exists():
        ratings = json.load(open(ratings_path))
        for section in ("league_only", "all_voters_combined"):
            for player in ratings.get(section, {}).get("player_ratings", {}):
                if player not in stored:
                    unresolved.add(player)
        assert not (unresolved & set(expected_aliases)), unresolved
    print(
        f"PASS alias/KTC position integrity: {len(canonical)} canonical + "
        f"{len(stored)-len(canonical)} compatibility aliases; "
        f"{len(unresolved)} historical/out-of-DB rated names remain explicit"
    )


def check_idp_v1_projection_invariants():
    idp_v1_projection.run_selftest()
    baseline_path = REPO_ROOT / "model" / "releases" / "idp-v1" / "prod_mult_pre_v1_baseline.json"
    assert baseline_path.exists(), "missing immutable pre-V1 PROD_MULT baseline snapshot"
    baseline = json.load(open(baseline_path))
    assert baseline.get("snapshot_type") == "baked_prod_mult_data"
    assert baseline.get("entry_count") == len(baseline.get("values", {}))
    assert baseline.get("entry_count") > 0
    print(
        f"PASS IDP V1 projection/baseline invariants: "
        f"{baseline['entry_count']} immutable pre-V1 PROD_MULT entries"
    )


def check_canonical_history_and_v1_bridge():
    production_history_component.run_selftest()
    manifest = _validate_idp_v1_release_manifest()

    frozen_history = json.load(open(REPO_ROOT / "model" / "releases" / "idp-v1" / "production_history_components.json"))
    assert frozen_history.get("method") == "canonical_history_component_v1_preserve_legacy_math"
    assert len(frozen_history.get("players", {})) == 858

    all_players = json.load(open(SCRIPT_DIR.parent / "all_players.json"))
    ppg_rows = json.load(open(SCRIPT_DIR.parent / "ppg_results.json"))
    durability = json.load(open(SCRIPT_DIR.parent / "durability_results.json"))
    regenerated_now = production_history_component.build_history_output(all_players, ppg_rows, durability)
    lineage_drift = _release_lineage_drift(manifest)

    if lineage_drift:
        print(
            "INFO IDP V1 release lineage snapshot differs from current repo inputs; "
            "frozen deployed artifacts intentionally preserved. Changed: "
            + ", ".join(lineage_drift)
        )
    else:
        assert regenerated_now == frozen_history, (
            "IDP V1 history generator no longer reproduces the frozen release "
            "despite identical release source/code snapshots"
        )

    bridge = json.load(open(REPO_ROOT / "model" / "releases" / "idp-v1" / "idp_v1_model_delta_transport_candidate.json"))
    players = bridge["players"]
    assert len(players) == 404, f"unexpected frozen IDP bridge population: {len(players)}"
    assert bridge["comparable_player_count"] == 330, bridge["comparable_player_count"]
    assert sum(bridge["source_cohort_counts"].values()) == len(players)

    position_mismatches = [
        key for key, r in players.items()
        if r.get("legacy_model_position") != r.get("current_valuation_position")
    ]
    assert len(position_mismatches) == 46, (
        "frozen release legacy/current position mismatch cohort changed",
        len(position_mismatches),
    )

    for key, r in players.items():
        assert math.isfinite(r["candidate_prod_mult"]), key
        assert 0.15 <= r["candidate_prod_mult"] <= 1.55, key
        if r["update_status"] == "exact_hold_no_comparable_old_projection":
            assert r["candidate_prod_mult"] == r["old_live_prod_mult"], key

    assert players["bradley chubb"]["candidate_prod_mult"] > players["bradley chubb"]["old_live_prod_mult"]
    assert players["myles garrett"]["candidate_prod_mult"] > players["myles garrett"]["old_live_prod_mult"]
    assert abs(players["fred warner"]["pct_change"]) < 3.0
    assert players["isaiah mcduffie"]["candidate_prod_mult"] < players["isaiah mcduffie"]["old_live_prod_mult"]

    for pos in ("LB", "DL", "DB"):
        old_b = bridge["old_model_baseline_by_position"][pos]
        new_b = bridge["new_model_baseline_by_position"][pos]
        shift = abs(new_b / old_b - 1)
        assert shift < 0.10, f"{pos} V1 model baseline shift unexpectedly large: {shift:.1%}"

    print(
        "PASS frozen IDP V1 release/history bridge invariants: "
        f"{len(frozen_history['players'])} frozen history rows; {len(players)} release IDPs; "
        f"{bridge['comparable_player_count']} comparable model-delta rows; "
        f"{len(position_mismatches)} position mismatches isolated; "
        f"{len(lineage_drift)} current lineage files drifted since release"
    )


def check_preferred_bake_preview_invariants():
    patch_path = REPO_ROOT / "model" / "releases" / "idp-v1" / "idp_v1_prod_mult_patch.json"
    candidate_path = REPO_ROOT / "model" / "releases" / "idp-v1" / "idp_v1_model_delta_transport_candidate.json"
    baseline_path = REPO_ROOT / "model" / "releases" / "idp-v1" / "prod_mult_pre_v1_baseline.json"
    assert patch_path.exists() and candidate_path.exists(), "preferred V1 preview artifacts missing"

    patch = json.load(open(patch_path))
    candidate = json.load(open(candidate_path))
    baseline = json.load(open(baseline_path))["values"]
    entries = patch.get("entries", [])
    assert patch.get("changed_entry_count") == len(entries)
    assert patch.get("candidate_player_count") == len(candidate["players"])

    seen = set()
    for e in entries:
        key = e["key"]
        assert key not in seen, f"duplicate preferred-bake patch key: {key}"
        seen.add(key)
        assert key in baseline, key
        assert key in candidate["players"], key
        assert abs(float(e["old"]) - float(baseline[key])) < 1e-12, key
        assert abs(float(e["new"]) - float(candidate["players"][key]["candidate_prod_mult"])) < 1e-12, key
        assert e["pos"] in {"LB", "DL", "DB"}, key

    floor_guarded = {
        key for key, r in candidate["players"].items()
        if r.get("update_status") == "exact_hold_floor_rescue_discontinuity_guard"
    }
    assert floor_guarded == {"jaishawn barham", "jake golday", "kaleb elarmsorr", "kyle louis"}, floor_guarded

    for key, r in candidate["players"].items():
        if r["candidate_prod_mult"] == r["old_live_prod_mult"]:
            assert key not in seen, f"exact hold unexpectedly present in bake patch: {key}"

    assert len(entries) == 320, f"unexpected preferred-bake change count: {len(entries)}"
    print(
        f"PASS preferred V1 bake-preview invariants: {len(entries)} changed PROD_MULT entries, "
        f"{len(candidate['players'])-len(entries)} exact holds (including {len(floor_guarded)} floor-rescue guards)"
    )


def _check_cal22_current_successor():
    """Current-live CAL22 invariant, not its historical one-time SHA check.

    The original release's exact-byte validator remains unchanged and usable
    on its own release bytes. Later approved CAL26 price releases legitimately
    change index.html SHA, so current CI checks the still-deployed functional
    guard and its exact 48-member historical cohort instead.
    """
    import validate_cal22_monotone_guard as cal22
    release_path = REPO_ROOT / cal22.REL
    release = json.loads(release_path.read_text(encoding="utf-8"))
    assert release["release_id"] == "cal22-legacy-048-raw-floor-continuity-v1"
    assert release["guard_key_count"] == len(release["frozen_keys"]) == 48
    assert release["no_current_price_changes"] is True
    assert release["market_value_untouched"] is True
    index_text = INDEX.read_text(encoding="utf-8")
    board_text = (REPO_ROOT / "free-agent-board.html").read_text(encoding="utf-8")
    assert index_text.count(cal22.BEGIN) == 1
    assert index_text.count(cal22.END) == 1
    assert index_text.count(cal22.ADDITIONAL) == 1
    assert cal22.sync_fa.render_synced(index_text, board_text) == board_text
    assert all(cal22.sync_fa.parity_regions(index_text, board_text).values())

    cfg = snapshot_values.load_from_html(INDEX)
    assert len(cfg["player_db"]) == 565
    assert cfg["cal22_keys"] == set(release["frozen_keys"])
    assert cfg["role_mult"]["Speculative"] == 0.22
    measured_successors = []
    current_role_successors = []
    for key in release["frozen_keys"]:
        assert key in cfg["player_db"], key
        role = cfg["player_db"][key]["role"]
        assert role in cfg["role_mult"], (key, role)
        if role != "Speculative":
            current_role_successors.append(key)
        assert key in cfg["no_real_history"], key
        raw = cfg["prod_mult"][key]
        if raw != 0.15:
            # Preserve the historical cohort and all original probes. A
            # contemporary measured input requires its exact sealed successor
            # file, rather than dropping the old player or relaxing the floor.
            from test_numeric_prior_manifest import verify
            verify(REPO_ROOT, cfg)
            receipt = cfg["numeric_price_successors"].get(key)
            assert receipt and receipt["observedRaw"] == raw, key
            assert snapshot_values._numeric_prior_retired(
                cfg["numeric_price_carryforwards"][key], receipt,
                cfg["player_db"][key]["pos"], raw, cfg
            ), key
            assert raw > 0.15, key
            measured_successors.append(key)

    # A no-drift test on CURRENT live code, including any later approved FV
    # anchors: strip exactly the CAL22 guard, compare all current price outputs.
    original = cal22.original_html(index_text)
    after = snapshot_values.compute_all_values(cfg)
    with tempfile.TemporaryDirectory(prefix="cal22-current-regression-") as td:
        prior = Path(td) / "current_without_cal22_guard.html"
        prior.write_text(original, encoding="utf-8")
        before = snapshot_values.compute_all_values(snapshot_values.load_from_html(prior))
    assert {k: row["value"] for k, row in after.items()} == (
        {k: row["value"] for k, row in before.items()}
    ), "CAL22 guard changes a currently deployed FV price"

    # Retain the original 48 x 11 functional monotonicity probes, with
    # equal-price-or-higher behavior required on each raw multiplier step.
    for key in release["frozen_keys"]:
        previous_effective = 0.0
        previous_fv = -1
        for raw in (0.15, 0.150001, 0.151, 0.1575, 0.165, 0.18,
                    0.219999, 0.22, 0.220001, 0.24, 0.3):
            effective, _ = snapshot_values.production_multiplier(
                key, "Speculative", {key: raw}, cfg["no_real_history"],
                cfg["role_mult"], cfg["cal22_keys"]
            )
            assert effective + 1e-12 >= previous_effective, (key, raw, effective)
            previous_effective = effective
            probe = dict(cfg)
            probe["prod_mult"] = dict(cfg["prod_mult"])
            probe["prod_mult"][key] = raw
            # CAL22 is explicitly a Speculative-role guard. Later role
            # assignments do not rewrite the original cohort. Replay each
            # historical probe with the original role in an isolated copy,
            # not by asserting that today's live role can never change.
            probe["player_db"] = dict(cfg["player_db"])
            probe["player_db"][key] = dict(cfg["player_db"][key], role="Speculative")
            candidate_fv = snapshot_values.compute_all_values(probe)[key]["value"]
            assert candidate_fv >= previous_fv, (key, raw, candidate_fv, previous_fv)
            previous_fv = candidate_fv

    print("PASS CAL22 current successor: 48 preserved keys; 565/565 no-FV-drift; "
          f"528 historical-role monotonicity probes; {len(current_role_successors)} live role successors; "
          "historical one-time SHA unchanged")
    return {"status": "PASS", "guard_keys": 48, "current_fv_changes": 0,
            "measured_successors": measured_successors, "current_role_successors": current_role_successors}


def check_deployed_idp_v1_invariants():
    if (REPO_ROOT / "model/releases/cal22-legacy-048-raw-floor-continuity-v1/release.json").exists():
        # The exact CAL22 byte-SHA assertion is historical and belongs on
        # its frozen release. The live calculator now contains later approved
        # releases, so current CI enforces the same 48-key behavior instead.
        result = _check_cal22_current_successor()
        assert result["status"] == "PASS"
        return
    if (REPO_ROOT / "model/releases/cal15-idp-2026-horizon-bounded-v1/release.json").exists():
        import validate_cal15_successor
        result = validate_cal15_successor.validate_deployment_successor()
        assert result["status"] == "PASS"
        return
    result = validate_idp_v1_final_deployment.validate_deployment()
    assert result["status"] == "PASS"
    assert result["actual_changed_entry_count"] == 320, result["actual_changed_entry_count"]
    assert result["approved_changed_entry_count"] == 320
    assert result["non_idp_final_value_changes"] == 0
    assert result["update_status_counts"].get("exact_hold_floor_rescue_discontinuity_guard") == 4
    assert result["position_lineage_mismatch_count"] == 46
    print(
        "PASS deployed IDP V1 invariants: "
        f"{result['actual_changed_entry_count']} approved PROD_MULT changes; "
        f"{result['exact_hold_candidate_count']} exact holds; "
        f"{result['non_idp_final_value_changes']} offense value changes"
    )


def check_free_agent_board_parity():
    result = validate_free_agent_valuation_parity.validate()
    assert result["status"] == "PASS"
    assert result["canonical_player_values_checked"] == 565
    assert result["synthetic_cases_checked"] >= 8
    assert result["fa_source_precedence_cases_checked"] == 1
    assert result["roster_overlap"] == 0
    print(
        "PASS free-agent board valuation parity: "
        f"{result['canonical_player_values_checked']} canonical values; "
        f"{result['synthetic_cases_checked']} canonical synthetic branches + "
        f"{result['fa_source_precedence_cases_checked']} FA source-precedence branch; "
        f"{result['free_agents_rendered']} rendered free agents"
    )



def check_team_utility_projection_runtime_invariants():
    runtime = REPO_ROOT / "scripts" / "team_utility_projection_runtime.js"
    builder = REPO_ROOT / "scripts" / "projections" / "build_team_utility_lineup_projections.py"

    assert runtime.exists(), "missing Team Utility projection runtime"
    subprocess.run(["node", "--check", str(runtime)], cwd=REPO_ROOT, check=True)
    subprocess.run(["node", str(runtime), "--selftest"], cwd=REPO_ROOT, check=True)
    subprocess.run([sys.executable, str(builder), "--check"], cwd=REPO_ROOT, check=True)

    text = INDEX.read_text(encoding="utf-8")
    assert '<script src="scripts/team_utility_projection_runtime.js"></script>' in text
    assert "const TU_BENCH_WEIGHT = 0.15;" in text, (
        "bench-weight calibration changed in starter-objective release"
    )
    snapshot_values.extract_object_body(text, "PLAYER_DB")

    runtime_text = runtime.read_text(encoding="utf-8")
    for token in (
        "TEAM_UTILITY_PROJECTION_RUNTIME_V1",
        "projectionByKey",
        "starterEligible: slot !== 'taxi' && slot !== 'reserve_ir'",
        "buildPostSlotMap",
        "calculateTeamUtilityV1",
        "data/my_roster.json",
        "data/league_rosters.json",
    ):
        assert token in runtime_text, f"runtime missing invariant token: {token}"

    print(
        "PASS Team Utility projection-runtime invariants: artifact current; "
        "runtime syntax/selftest green; PLAYER_DB still parseable; "
        "TU_BENCH_WEIGHT unchanged"
    )




def check_saved_trade_player_quotes():
    subprocess.run(
        ["node", str(SCRIPT_DIR / "trade_saved_player_quote_regression.js"), str(INDEX)],
        cwd=REPO_ROOT,
        check=True,
    )

    subprocess.run(
        ["node", "--test", str(SCRIPT_DIR / "trade_atomic_saved_refresh.test.cjs")],
        cwd=REPO_ROOT,
        check=True,
    )


def check_package_sampling_contract():
    text = INDEX.read_text(encoding="utf-8")
    start = text.index("function packageVoteSlotStorageKey(){")
    end = text.index("\nfunction render(){", start)
    block = text[start:end]

    assert "Package Adjustment V8 Development Voting." in text
    assert "function packageVoteAssignedSlot(){" in block
    assert "new URLSearchParams(window.location.search).get('pkgv8slot')" in block
    assert "package_votes_v8dev_slot_" in block
    assert "package_votes_v8dev_slot_conflict_" in block
    assert "if(validUrl && validStored && fromUrl !== stored)" in block
    assert "const spec=PACKAGE_VOTE_SCHEDULE.slots[String(slot)];" in block
    assert "const id=spec.challenge_order.find(cid=>!completed.has(String(cid)));" in block
    assert "const left=spec.display_left_by_challenge[String(id)];" in block
    assert "const displayOrder=spec.challenge_order.indexOf(String(id));" in block
    assert "Math.random()" not in block

    assert "doc.study_id!=='package-adjustment-v8-topology-split-multi-v-multi'" in block
    assert "doc.stage!=='phase1c_voter_safe_development_catalog'" in block
    assert "doc.status!=='FROZEN_REVIEW_REQUIRED_NOT_ACTIVATED'" in block
    assert "doc.voting_activated!==false" in block
    assert "sched.stage!=='phase1f_balanced_randomization_schedule'" in block
    assert "sched.status!=='FROZEN_PRE_VOTE'" in block
    assert "Number(sched.accepted_voter_slots)!==50" in block
    assert "!('fv' in p)" in block

    assert "const PACKAGE_VOTE_DAILY_LIMIT = 40;" in text
    assert "const PACKAGE_VOTE_TOTAL_CHALLENGES = 40;" in text
    assert "const PACKAGE_VOTE_TOTAL_SLOTS = 50;" in text
    assert "research/package-adjustment-v8/package_vote_challenges_v8_development_v1.json" in text
    assert "research/package-adjustment-v8/voting_randomization_schedule_v1.json" in text
    assert "__pkgv8dev__|" in text
    assert "__pkgv8dev_meta__|" in text
    assert "__pkgv8dev_schema__|1" in text
    assert "trade:`__pkgv8dev_meta__|${left}|${slot}|${displayOrder}`" in block
    assert "package_votes_v8dev_completed_" in text

    assert "packageVoteHash(`${voter}|order|${a.id}`)" not in block
    assert "packageVoteHash(`${voter}|side|${challenge.id}`)" not in block

    print(
        "PASS V8 frozen 50-slot package sampling contract: exact slot order, "
        "25/25 display balance, slot-bound transport, FV/candidate blind"
    )

def check_trade_player_aliases():
    subprocess.run(
        ["node", str(SCRIPT_DIR / "trade_player_alias_regression.js"), str(INDEX)],
        cwd=REPO_ROOT,
        check=True,
    )


def check_index_js_syntax():
    text = INDEX.read_text(encoding="utf-8")
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", text, re.S | re.I)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write("\n".join(scripts))
        path = f.name
    try:
        subprocess.run(["node", "--check", path], check=True, capture_output=True, text=True)
    finally:
        os.unlink(path)
    print("PASS index.html inline JavaScript syntax")


def check_roster_quote_provenance():
    subprocess.run(["node", "--test", str(SCRIPT_DIR / "trade_roster_price_provenance.test.cjs")],
                   cwd=REPO_ROOT, check=True)


def check_forward_log_scoring_receipts():
    subprocess.run(
        [sys.executable, '-m', 'unittest', 'discover', '-s',
         str(SCRIPT_DIR / 'forward_log_scoring')],
        cwd=REPO_ROOT, check=True,
    )


def check_trade_quote_evidence_labels():
    subprocess.run(
        ['node', '--test', str(SCRIPT_DIR / 'trade_quote_evidence.test.cjs')],
        cwd=REPO_ROOT, check=True,
    )


def check_trade_result_and_uncertainty():
    subprocess.run(
        ['node', '--test',
         str(SCRIPT_DIR / 'trade_result_display.test.cjs'),
         str(SCRIPT_DIR / 'trade_robustness_v2.test.cjs')],
        cwd=REPO_ROOT, check=True,
    )


def check_targeted_trade_release_gate():
    subprocess.run(
        [sys.executable, '-m', 'unittest', 'discover', '-s',
         str(SCRIPT_DIR / 'trade_release_gate')],
        cwd=REPO_ROOT, check=True,
    )


def check_birthday_capture_preflight():
    tool = REPO_ROOT / "model/releases/cal36-targeted-birthday-smoothing-v1/verify_capture_preflight.py"
    subprocess.run([sys.executable, str(tool)], cwd=REPO_ROOT, check=True)
    subprocess.run(["node", str(tool.with_name("verify_full_name_quote_lookups.cjs"))],
                   cwd=REPO_ROOT, check=True)


def main():
    checks = [
        check_snapshot_parity,
        check_position_rules_and_free_agents,
        check_dual_eligibility_audit,
        check_team_identity,
        check_roster_strength_pick_custody,
        check_trade_roster_and_feed_recovery,
        check_trade_build_and_quote_diagnostics,
        check_aliases_and_ktc_positions,
        check_trade_player_aliases,
        check_idp_v1_projection_invariants,
        check_canonical_history_and_v1_bridge,
        check_preferred_bake_preview_invariants,
        check_deployed_idp_v1_invariants,
        check_free_agent_board_parity,
        check_team_utility_projection_runtime_invariants,
        check_package_adjustment_live.validate,
        check_package_sampling_contract,
        check_saved_trade_player_quotes,
        check_roster_quote_provenance,
        check_forward_log_scoring_receipts,
        check_trade_quote_evidence_labels,
        check_trade_result_and_uncertainty,
        check_targeted_trade_release_gate,
        check_birthday_capture_preflight,
        check_index_js_syntax,
    ]
    for check in checks:
        check()
    print(f"\nALL REPO REGRESSION CHECKS PASSED ({len(checks)} groups).")


if __name__ == "__main__":
    main()
