# Same-Day ACH Windows & Settlement Specification

## Same-Day ACH windows (standard Fed schedule, ET)
| Window | Submission deadline | Settlement |
|--------|---------------------|------------|
| 1      | 10:30 AM            | 1:00 PM    |
| 2      | 2:45 PM             | 5:00 PM    |
| 3      | 4:45 PM             | 6:00 PM    |

Entries submitted before a window's deadline settle that day; after the last deadline they roll to
the next processing day.

## Settlement model
- MNB: ACH-Hub settles automatically to CoreOne.
- CCB (today): PaymentCenter posting files are imported **manually** into LedgerPro.
- At cutover: CCB moves to **automated** settlement via ACH-Hub -> CoreOne.

## Sunday processing
MNB runs Sunday-night processing. **CCB clients move to Sunday-night processing at cutover**, so
settlement timing for early-week entries changes; clients must be notified.
