# LOG Fair Value controlled validation sprint

Research only. Do not change historical fantasy totals, approved anchors,
price formulas, or production merely because a proxy passes.

## A. Small-sample uncertainty, not a price change

Recreate W6 offense efficiency rows using the previous verified receipt
schema. Same point estimate for both methods: fitted constant zero
lift from trailing position/route average (not a projected player price).
Aim for an 80% **future efficiency** interval, not an 80% FV interval.
Baseline = development absolute-error 80% conformal order statistic.
Candidate = same procedure on absolute errors divided by
sqrt(1+35 / early opportunities); multiply the resulting scale by that
player's same factor. Development 2014–2021, separate 2022 check, final
2023–2025. Evaluate all <= or >= 50-number bins, fixed ex ante, using
rated players with 25 future opportunities. Report coverage, widths,
proper interval score (lower is better), and worst subgroup coverage.
Advance per position only if pooled interval score improves by >=3%,
improves in at least two final seasons, coverage is 75–85%, and
small-sample coverage is not worse by more than 3 percentage points.
An 80% coverage claim is not implied for actual FV on this evidence.

## B. Continuous age and workload retention, tested separately

Use annual year-end RB/WR cohorts (>=50 carries+targets in anchor season
and observed at least four offensive opportunity games). Exact nflverse
GSIS birth dates; age as of Dec 31 of that anchor year. No future stats in
features; absent future seasons count as zero, not exclusion of retirees.
Outcome: 65% first future year plus 35% second future year, all schedules
normalized to equivalent 17 team games using games.csv (canceled 2022
team games handled per team when stable, otherwise regular-season nominal
counts). Rushing/receiving points use the same LOG mapped stats as A.

The shared forecast base is a trailing rate: 70% anchor points per
opportunity and 30% prior season when at least 25 opportunities, plus an
estimated fixed position/sample-band future volume learned on development.
Compare four arms independently with training-only absolute-error scale
calibration:
1. No age effect (common base).
2. Current age formula shape: call existing snapshot age functions on a
   neutral Starter role at fixed production = 1.0, interpolate RB exact age,
   use incumbent WR integer age. This is a shape comparator, not a historical
   reconstruction of approved prices or birthday receipts.
3. Continuous age risk: estimate a normalized continuous age multiplier
   from development outcome/base ratios, by two-year age bins, shrink by 20
   neutral observations, bound to [0.70,1.25], then linearly interpolate.
   After age 27 RB / age 29 WR monotone nonincreasing.
4. Workload retention: still no age term; estimate availability from two
   past years' fractions of weeks with an offensive opportunity (a role
   proxy, not injury status), with four pseudo-games at baseline 0.75;
   normalize to factor 1 at 0.75 and bound [0.70,1.25]. This is a separate
   candidate. No multiplying age and availability together.
Development anchors 2014–2018 (targets through 2020), then two
non-overlapping holdout outcome blocks: anchor 2021 (2022–23) and anchor
2023 (2024–25). No selection/threshold tuning against those blocks.
Pass historical rank and price-proxy gate only if pooled absolute points
error improves at least 5% vs both no-age and current shape, no block
worsens vs the strongest comparator, pooled rank correlation is not
lower, and mathematical bounds and post-peak constraints hold.
Additional replication and point-in-time live quote parity would still
be required before any center changes.

## C. Frozen position-weight challenge and release blast radius

Re-run the already registered bridge_50 vs its 2026 frozen incumbent
with the original weekly allocation and target; audit early Weeks 1–7
and later Weeks 8–14 independently at the same fixed thresholds without
choosing a new variant. Report strongest per-position-pair regressions.
Separately apply bridge ratios in-memory to today's exact canonical and
roster-hydrated quote board, preserving explicitly fixed owner prices.
No changes to values on disk. Require >=1 percentage point better
aggregate in both chronological week blocks, no material (2 pp)
persistent major position pairing regression (>=100 comparable pairs),
and no unexplained quote move above 10% as a deployed-price safety
tripwire. This check does not override the standing research-only
approval or prove multi-year pricing validity.

## D. Drafted rookies: exact NFL draft slot versus round buckets

Separate no-history study for incoming RBs and WRs (not fantasy draft-pick
price). Freeze at NFL draft with position and actual NFL overall pick only;
never use later NFL coaches, roster membership, rookie redraft results,
or career summary columns. Score availability-inclusive mapped LOG
offensive points in first two seasons, 65/35, with absent NFL stats as
zero only for exact joined identities. Report unmapped drafted players.
13–18 classes train (outcomes through 2019); classes 2020, 2022, and 2024
are preselected non-overlapping two-year holdouts.

- Control: by-position, by-NFL-round median of the development outcomes,
  falling back to the nearest supported round if empty. For a binary
  useful-start threshold at weighted 100 LOG production points, use the
  round's training hit frequency with one success/one miss smoothing.
- Candidate: weighted median of outcomes and weighted hit rates with a
  Gaussian kernel on log overall pick (bandwidth 0.45), shrink hit rate
  with the same one success/one miss, and pool adjacent increases to
  enforce nonincreasing expected outcomes along the draft. Do not tune
  the kernel or alter evaluation blocks after inspecting results.
- Advance to quote-shadow review only if point MAE improves at least 5%,
  rank accuracy increases, hit Brier error does not increase, and
  at least two of three holdout classes improve. Estimates must be
  nonnegative, probabilities in [0,1], and both curves monotone. This
  does not supplant the existing No-History model, which may contain
  prospect-specific evidence not tested here.

Audit note for B: an unavailable development-only workload band falls
back to the nearest populated band (lower band breaks ties). A rookie
has no pre-NFL season in the lookback; the prior season is not counted as
missed time. These rules do not change cohort years or decision thresholds.

## E. End-of-season workload trend as a separate production term

On B's same RB/WR cohorts, test a different hypothesis: does late-season
volume forecast later volume better than the whole anchor season's
workload level? Keep per-opportunity production, age and prior age
adjustments fixed between variants. Compare (1) B's whole-season
workload-band baseline, (2) simple carry-forward of full-season
17-game-normalized opportunities, and (3) B baseline multiplied by a
bounded late-minus-early opportunity signal. Split anchor W1–8 and W9
to the end, divide by calendar weeks (byes and missing time included),
and use (late pace minus early pace) / full-season pace; cap that
difference to [−1,+1]. Choose only from slopes 0, .10, .20, .30 using
development absolute error in future opportunities, not points. Ratio
is bounded [0.70,1.30]; no price is multiplied. Outcomes and two
non-overlapping holdouts are as in B. Requires at least 5% lower future
volume MAE than both controls, no block worse than band baseline,
and no worse calibrated future points forecast. All thresholds are
diagnostic, not a direct release gate for today's production formula.

## F. Trade-backed evidence coverage, no outcome-price fitting

Count strictly pre-creation exact player-only 1:1 and more general
player-only completed transactions in the existing prospective archive
and reconcile against the exact trade-comps transaction IDs for 2026.
Do not backfill current values onto historical transactions. Separately
count mixed/pick-only baseline evidence and all trades with archive
coverage. No estimating a price effect if fewer than 30 strict admissible
trades and 10 in each non-overlapping half; conversion of executed-trade
agreement into objective dynasty performance is not assumed.

## G. Stress the most promising age result without refitting it

This is a sensitivity study, not a second confirmatory gate. Freeze the
two curves from B and its calibration coefficients; measure paired MAE
differences for WR and RB with player-ID-cluster resampling, by
overlapping-age support bucket, and for different fixed weights on the
first versus second future season. Keep the preregistered B verdict.

Separately transport only the age factor to the already dated preseason
Age Curve V2 quote components; compare preseason controls and the new
curve against realized 2026 W1–7 and W8–14 separately. This is a retrospective
transport check of the new curve against a frozen base, not a claim that
the new predictions were published preseason. Do not fit to 2026, and do
not use incomplete Week 15. A shadow quote replay for WR uses exact
unique Sleeper identities and verified DOB, preserves manual anchors,
never changes current quotes, and reports rather than hides shifts over
10%. These tests cannot turn a failed B gate into a pass.

## H. Archived Production V2: a reproducible shortlist, not winner-picking

Audit the already-registered Phase 8 monitoring reference versus the
preseason deployed control on non-overlapping Weeks 1–4, 5–8, and 9–14.
Separately run a retrospective selection rule that can only see Weeks
1–4: select exactly one preseason card with zero FantasyPros weight
(the ongoing provider constraint), highest Spearman on active-game PPG,
ties by variant ID. Score it unchanged in Weeks 5–8 and 9–14. For each,
also report frozen FV vs total available production, active cohorts,
and within-position stage results. Do not count pairwise comparisons
as independent observations. A research shortlist requires at least
.02 improvement in active PPG rank correlation in each later block,
no aggregate regression in total production FV rank in either block,
and no >=.02 within-position deterioration in both later blocks with
at least 20 named players. Any success is retrospective on the existing
2026 board. It is not an immediate activation, a contemporaneous current
quote comparison, or permission to consume paid feeds.

## I. Do sensitivity bands forecast actual quote drift?

This is an operational diagnostic, not evidence of intrinsic player value.
Use the first available archived snapshot each ISO week, and for each
anchor choose the earliest later archived snapshot at least 14 and no
more than 28 days away. Fit only outcomes available on or before Oct 31;
test only anchors starting Nov 8 onward. Join both snapshots by unique
exact Sleeper ID and same primary position, corroborated by the date's
projection identity. Reject a missing or mismatched uncertainty center.
Compare the already published sensitivity band to a no-refit position
band using the 80th percentile of training absolute relative quote drift.
Score coverage, average span and proper interval score normalized by the
starting quote. Also show a sensitivity subset with unchanged global
position/role/age controls. No inference of 80% dynasty value coverage,
no default change if there are fewer than four later distinct target
dates, and no alteration to the production range semantics.

## J. League-vote Market Value as a fixed, small FV signal

Fixed non-overlapping 2026 outcomes W1–6, W8–10, W11–14. For each use the
last archived snapshot strictly before its NFL first kickoff (America/New_York
game schedule timestamps converted to UTC). Match exact unique archived
Sleeper IDs, same primary position, and the archived market-to-FV center.
Require the actual historical market artifact's digest recorded inside the
snapshot. Do not substitute today's revised votes or values. Original
market methodology must explicitly pass legacy same-position evidence or
the V2 method's own robustness flag; keep these distinct and report both.
For eligible quotes, compare frozen raw FV to 85% FV / 15% Market Value
at a bounded +/-10% change. Also report uncapped Market Value alone as a
diagnostic. Primary outcome is realized LOG total production over each
future window; use the existing completed outcome archive with absent
producing players as zero only when the exact identity is verified.
Report within-position results and excluded coverage. Require >=.02
rank improvement in each diagnostic window and no persistent position
loss of >=.02 with 20+ players. This tests a production proxy, not
whether LOG managers would actually pay a different dynasty price.

## K. Can a much smaller position-weight step preserve the signal?

Test a single specified sensitivity arm, one-quarter of the already
frozen bridge_50 distance from the deployed weights. This fraction is an
arithmetic cap check (the raw bridge changes RB by about 37%, whose
quarter distance is about 9.3%), not a search over blend weights.
Preserve every owner anchor and every unrelated production input. Run
the exact same current shadow engine and frozen weekly target used in C.
Because C's results were already observed, this is explicitly
retrospective sizing, not independent confirmation. Report whether
the same numerical gates would pass and do not promote even if they do.

## L. IDP tackles and splash plays have different sample reliability

Test only the per-snap production component, not market values, weekly
lineup replacements, or IDP positional weights. Require exact PFR-GSIS
joins and a stable PFR defensive-position label; no special handling
for dual eligibility. Current 2026 official box scores audit category
conversion only. Core components are solo tackles, assisted tackles,
sacks, interceptions, and passes defended. Omit TFL/QB hits, return and
fumble points, and other scoring categories rather than guess their
historical equivalence.

Annual anchor eligibility: >=200 verified defensive snaps. Fit 2017–19
anchors; separate holdout 2021 (2022–23) and 2023 (2024–25). Use
65/35 next-two-season mapped points and snaps. Baseline forecasts
observed tackle plus splash points per snap. Candidate keeps tackle
rate unchanged, shrinking only sacks/interceptions/pass-breakup
points toward the same-position development average. Freeze
pseudo-snap count from [0,100,200,400,800] by development-only future
rate MAE per position. Primary target per 100 future snaps requires
at least 200 weighted future snaps; secondary total production includes
zero-workload outcomes and an identical banded common snap projection.
Require >=5% lower rate error vs raw, improvement in both holdout
blocks, no worsening in total forecast error, and 2026 audit mapping
>=95% comparable within 0.01 points for the included categories.
A success is a historical component-level lead, not a release.

Source audit amendment for L, before fitting: nflverse player-stat tackle
categories did not reproduce the same games' Sleeper tackle categories
(solo 1,877/2,247 exact and assists 1,931/2,247 exact on the direct field
crosswalk). Do not substitute those labels. Use annual Sleeper regular-season
stat rows for the named scoring fields, exact ID joins, and PFR solely for
defensive snap denominators. The 2026 audit compares Sleeper raw categories
scored using the LOG settings to the separate official LOG matchup totals.
No candidate, outcome dates, or accuracy thresholds changed.

Follow-up L2 is diagnostic only, with the same fitted smoothing and priors:
player-ID clustered intervals for the locked historical comparison, plus
a 2025-anchor transport test on separately scored 2026 Weeks 1–7 and
8–14 (also show 1–14). A diagnostic row requires >=200 realized snaps.
No tuning against 2026, no Week 15, no use of 2026 in historical model
selection. Use the actual 2026 full LOG totals as a separate sensitivity
target when complete raw weekly receipts can be joined by exact identity.

## M. Forward shadow receipt for the surviving IDP signal

Freeze baseline and smoothed splash rates from **2026 Weeks 1–14 only** for
the two positions that met L's criteria. Exact stable GSIS identity and
>=200 defensive snaps; preserve tackles, other LOG categories, roster
ratings, and every FV price. Save source receipt digests and sample
sizes. The first untouched LOG regular-season evaluation will be Weeks
16–17 (Week 15 was already under way). Treat those two weeks as a
pipeline check only. Evaluate later, separately dated prospective
games before any formula change. A live-price gate also needs full
LOG points or realistic lineup contribution, point-in-time current
formula parity, capped board moves, and no double counting of production
inputs that already estimate opportunity or role.

Diagnostic L3: without retuning, tag anchor splash rates >=1.5x their
development position average. Compare one-period spikes to repeat
evidence (the preceding season also >=1.5x with at least 300 snaps).
A player without enough previous data is labeled separately. Check
whether shrinking a persistent playmaker is materially more harmful
than shrinking a one-period spike. This is a subgroup safety diagnostic
with small samples, not an exception to the model selected in L.

Diagnostic L4, ranking rather than average error: on L's existing
historical rated rows (same >=200 future snaps and same fixed k),
compare within-position Spearman and top-quartile precision. The
forecast teams are allowed identical alert counts every time. Show
both disjoint holdouts separately; no threshold or model parameter
is estimated from this diagnostic. A rate-MAE win does not
automatically imply better prospect ordering.

Diagnostic L5: hold the 800 pseudo-snaps fixed and ask whether a
nominal role-specific prior adds anything beyond the broad position
prior. Evaluate PFR-listed CB vs safety and DL edge vs interior,
using the group covering >=80% of the player's anchor-season
defensive snaps; ambiguous positions use the broad prior. No LB
subgroup inference, since historical PFR linebackers are mostly
labeled only as LB. Train each subtype rate using the same 2017–19
rows, at least 20 observations and 30,000 cumulative snaps, with
15,000 pseudo-snaps at the broad position rate. Test the same
holdouts as L solely as a sensitivity check; no winner selection,
no inferred alignment, and no price changes.

Diagnostic L6: compare the selected 800 pseudo-snap candidate to an
additional no-player-splash baseline (100% position-average future
splash rate, tackles still fixed). Do not search more k values or
replace the registered variant after observing holdout data. Report
whether 800 is uniquely supported across historical and 2026 diagnostic
windows or whether only the general damping direction is supported.

## O. Current quote coverage of the forward IDP signal

Read the exact roster-hydrated production quote board without changing
it. Match its exact, unique Sleeper IDs to the frozen GSIS records using
the committed identity cache; require matching position and validate the
existing fixed-price controls. Report what share of current LB/DB quotes
have eligible signal coverage, offense/nonmatching quotes excluded, and
how different the underlying production rates are. Do not convert
a rate change to FV or assume a missing record should be discounted.
This is a coverage and size audit, not scientific evidence for prices.
