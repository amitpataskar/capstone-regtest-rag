# Cutover Constraints & Non-Negotiables

## Non-negotiables (must hold at Horizon Weekend)
- N1: 100% of CCB transactions screened (sanctions + AML) from day one.
- N2: 100% of originator profiles loaded and validated BEFORE go-live.
- N3: 100% of warehoused / future-dated entries migrated.
- N4: Correct settlement posting in CoreOne.
- N5: Tested, twice-rehearsed rollback.

## Constraints
- All CCB ACH systems decommission simultaneously (no phased approach).
- ACH-Hub has no API — all integration is file/batch.
- Production load of originator data uses spreadsheet-based templates; load is verified 4-6 weeks
  before cutover, with a daily delta list maintained until go-live.

## Open decisions
- **Sunday-night processing for CCB clients at cutover is DEFERRED** — not yet confirmed.
- Whether CCB email-confirmation journey is replicated on day one or phased.
- Final correspondent/settlement timing sign-off.
