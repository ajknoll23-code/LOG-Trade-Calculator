# Capture the prices managers actually saw, without rewriting old studies

Existing prospective capture reads uncertainty-artifact centers. They are intentional inputs for that archive, not guaranteed to equal the hydrated Trade Desk quotes. On the **same pinned base revision** the consumer opens with 565 quotes and reaches 661 after official roster data. Exact unique Sleeper IDs identify 653 hydrated quotes. Of those, 491 match the old archive input exactly, **68 have a different FV** (20 by more than 100), and **94 lack an exact artifact ID match**. The other eight hydrated rows do not have a sufficiently exact unique ID and should remain excluded. This audit is same-build coverage, not proof that past trades saw different numbers from their historical lookups.

Example: Brian Thomas has 3,189 in the archived-center lens and **3,542** in the roster-loaded exact replay of the same commit. Genuine player and pick quote fixes are distinct from correcting the archival lens. Do not fix an evidence mismatch by changing a price or rewriting the original archive. [Full aggregate receipt](ARCHIVE_QUOTE_SOURCE_AUDIT.json).

## Separate shadow receipt

The read-only full quote receipt compares exact rows across all three roster load orders and records the public inputs' hashes. A historical replay is explicitly labeled and cannot become prospective. An actual future artifact needs an immutable source and independently verified **publication** and **archival first-observed** timestamps and matching payload hash. The local CLI cannot verify the external service, so a trusted verifier must supply that metadata; it never manufactures its own independent receipt.

The selection core checks those times in order and strictly before the completed transaction, rejects stale captures, nonunique exact IDs and changed payloads, and does not treat an unknown pick tier as an exact price. A mixed trade can retain exact player context but needs a separately verified pick receipt before qualifying. No automatic workflow is installed and no archived trade, current quote, or evidence timestamp has changed. Do not attach this to the frozen study by rewriting its field definitions; use a separate stream when explicitly activated.

Reproduce: run `node full_quote_capture.cjs <pinned-calculator> <scratch-frozen.json> --replay-at <real-observation-clock>`, `node audit_archive_quote_source.cjs <pinned-calculator> <scratch-frozen.json>`, and `node --test select_runtime_pretrade_receipt.test.cjs`.
