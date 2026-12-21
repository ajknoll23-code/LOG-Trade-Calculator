# Historical Pages custody helps audit archived prices, not backdate them

GitHub stores server-timed public Pages workflow records. For the eleven archived post-V6 completed deals, a successful Pages build could be pinned before each trade. Exclude one deal while another Pages deployment was in flight. For the other ten, re-evaluate the index and roster files from that exact immutable revision at the original transaction timestamp. The last successful Pages workflows ended between 0.033 and 7.64 hours before their transactions. All three roster load orders matched for these reconstructed inputs. This is a same-revision historical reconstruction; no one observed the user's website browser on the old date and no present capture is treated as a pre-trade receipt.

That recovered **20 of 20** player IDs in ten replayable transactions. Among 18 that the earlier stored evidence priced, **five** differ in this reconstruction. The two earlier missing player quote IDs (Kendal Daniels and Tony Adams) are both present in their immutable historical builds, so absence under the earlier static source did not mean those players had no display quote. A recovered figure is not an endorsement of its correctness. The official manager's executed marketplace judgment is also not an observed equal-price label. No current or past evidence was overwritten, and all 11 transactions still contain picks.

One archived 1-for-2 case illustrates the difference. The earlier stored player quote for David Bailey was **3,313**, whereas after the [historical successful Pages deployment](https://github.com/ajknoll23-code/LOG-Trade-Calculator/actions/runs/36734000738) same-build hydration reconstructs **3,654**. The candidate singles and archived pick price are a separate matter: keeping the pick receipt fixed isolates a 341 FV change in player inputs, not a new preference for or against package size.

Keep the existing exact prospective study frozen. Use this audit only to explain why a separate independently timestamped full-runtime capture is needed, not to count historic trades as fresh evidence. Check externally fetched inputs at any future study launch separately; this reconstructed public bundle cannot prove the old browser had identical cached data.

Reproduce with a pinned copy of the evidence repository and a fresh local directory:
```sh
python <research-dir>/pages_prior_workflow.py <pinned-calculator> > DEPLOYMENT_STAMPS.json
python <research-dir>/download_pin.py
node <research-dir>/replay_pages_release_at_trade.cjs <pinned-calculator> "$(pwd)" > HISTORICAL_PAGES_REPLAY.json
```
GitHub may prune old workflow metadata; recorded aggregate receipts are included.
