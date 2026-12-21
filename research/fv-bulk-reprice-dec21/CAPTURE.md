# Capture more pre-decision evidence, not more guesses

The prior archive makes a real honest-value test sparse. We audited 349 successful LOG waiver claim events in the saved 2026 receipt set; only **five** could be matched to both a pre-submission quote and a same-position forecast with sound identity. None of the waiver-bid week/position cells had enough comparable outcomes. The 116 failed claims were not counted as accepted payments. A separate football-only test had 88 matched claims with the next three settled games available; simple weekly scoring forecasts ordered 62.8% of pairs in the small macro average versus 46.0% for winning FAAB bids. That is a small sanity check, not a price anchor, and those bids clear under manager-specific budgets and roster needs.

The archive should capture **the real calculator board**, not just the 565 static rows. The read-only [full quote capture](full_quote_capture.cjs) reproduced 661 actual runtime quotes across all three data hydration orders and admitted **653 unique exact IDs** for future numeric joins. Eight missing/duplicate IDs remain fail-closed. It refused a modified checkout that claimed to be live and refused conflicting hydration prices. No snapshot has been adopted by a workflow; it is a verified local candidate for future archival use.

```sh
# Published revision must be verified independently before calling this.
node full_quote_capture.cjs /clean/published/checkout /private/research/full-quote-preview.json --published-ref EXACT_GIT_SHA
node --test full_quote_capture.test.cjs
# No pricing evidence may be recovered from a post-event replay.
node full_quote_capture.cjs /checkout /private/research/retrospective-only.json --replay-at 2026-12-21T02:56:00Z
```

The local timestamp is not sufficient. For prospective results, independently archive the exact bytes with a GitHub artifact or an equivalent timestamped, immutable project record, retain its receipt, and require the date to be strictly before the transaction or bid **submission**. Price captures must meet current-data expiry and full quote-sheet parity, then match a separately frozen eligible forecast when grading. Do not publish the raw waiver receipts, the owner/account identifiers, or individual historical bid data in a public repo.

Use the [pilot plan](PROSPECTIVE_PILOT.md) to collect cleaner league preference evidence only if the owner wants to run it. No ballot or notification to other managers was sent or scheduled.

## Grade only genuinely later trades

The owner-only archived December quote packet holds existing FV and both hypothetical quote versions by exact ID. Its independent Library creation timestamp is 2026-12-21 04:56:06.958978 UTC. The paired [future scorer](prospective_trade_score.py) requires a verified archive timestamp and packet SHA-256; it checks submission (not just processing) time, exact player custody, no pick/FAAB terms, and an eight-day expiry from the original capture. It admits **zero** of the 27 prior accepted LOG trades for that fixed packet. This is the expected pre-decision result, not a failed match or evidence against the candidate.

```sh
python -m unittest -v test_prospective_trade_score
python prospective_trade_score.py /private/version-zero.json /private/sleeper-transaction-receipts /private/result.json \
  --archive-sha256 EXACT_PRIVATE_PACKET_SHA256 \
  --independently-verified-archive-at ISO_SERVER_CREATION_DATETIME
```
