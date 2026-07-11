# Returns & Notifications of Change (NOC) Specification

## Returns handling (functional)
Inbound returns are routed to the originator with the correct reason code.

| R-code | Meaning (standard NACHA)                  | Routing |
|--------|-------------------------------------------|---------|
| R01    | Insufficient funds                        | Originator, may re-present |
| R02    | Account closed                            | Originator, stop |
| R03    | No account / unable to locate             | Originator, stop |
| R04    | Invalid account number                    | Originator, correct + resubmit |
| R07    | Authorization revoked by customer         | Originator, stop |
| R10    | Customer advises unauthorised             | Originator — **timing/handling not yet specified** |
| R16    | Account frozen                            | Originator, hold |
| R20    | Non-transaction account                   | Originator, stop |
| R23    | Credit entry refused by receiver          | Originator, review |
| R29    | Corporate customer advises not authorised | Originator, stop |

## NOC handling (functional)
NOCs are surfaced to the originator, who must apply the correction within **6 banking days** (NACHA).

| C-code | Correction needed                         |
|--------|-------------------------------------------|
| C01    | Incorrect account number                  |
| C02    | Incorrect routing number                  |
| C03    | Incorrect routing AND account number      |
| C05    | Incorrect transaction code                |
| C07    | Incorrect routing, account, and tx code   |

## Behavioural change for CCB
On PaymentCenter, NOCs were auto-applied by the platform. On ACH-Hub they are pushed to the
originator to action — a change CCB clients must be told about.
