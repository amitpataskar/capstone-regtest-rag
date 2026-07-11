# Reconciliation Specification

## Daily reconciliations (controls)
1. **Submitted vs settled** — entries submitted to the network reconcile to settlement postings in CoreOne.
2. **Processed vs screened** — every processed entry must have passed ScreenGuard (sanctions) and AlertWatch (AML). Counts must match daily.
3. **Returns/NOC applied** — returns and NOCs reconcile to originator notifications.

## Granularity
- Reconciliation is performed at the originator and batch level.
- Discrepancies are logged with a correlation ID linking file -> batch -> entry -> settlement.

## Cutover note
CCB previously reconciled manually during the manual settlement import. Automated settlement removes
that manual checkpoint; the daily reconciliations above become the primary control.
