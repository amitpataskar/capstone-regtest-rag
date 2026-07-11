# System Landscape — MNB vs CCB

All entities fictional. Integration types describe how each system exchanges ACH data.

| Capability            | MNB (surviving)            | Integration | CCB (migrating)              | Integration |
|-----------------------|----------------------------|-------------|------------------------------|-------------|
| Core banking          | CoreOne                    | file/batch  | LedgerPro                    | manual      |
| ACH processing        | ACH-Hub (outsourced)       | file (no API)| PaymentCenter (in-house)    | file        |
| Commercial origination| BizPortal                  | API         | CascadeWeb                   | file        |
| Consumer origination  | RetailApp                  | API         | (none — branch/phone)        | manual      |
| Direct-send clients   | FileDrop SFTP              | SFTP file   | FileDrop SFTP                | SFTP file   |
| Call-in ACH           | (eliminated)               | n/a         | phone-initiated (ACTIVE)     | manual      |
| Sanctions screening   | ScreenGuard                | batch file  | PaymentCenter built-in       | inline      |
| AML                   | AlertWatch                 | batch file  | PaymentCenter built-in       | inline      |

## Key structural facts
- MNB has ~80 origination points; CCB has ~4. Breadth (not volume) drives MNB integration cost.
- ACH-Hub is outsourced and **file/batch only — no API** (real-time monitoring not possible).
- CCB screening is **inline** (hold-and-decide); MNB screening is **batch** — a model change at cutover.
- CCB call-in ACH initiation is still active (no MNB equivalent).
