# NACHA Format Mapping Spec (PaymentCenter -> ACH-Hub)

Both platforms produce standard NACHA files (94-character records), but dialect details differ and
must be translated so ACH-Hub accepts CCB-origin files.

## NACHA record types (standard)
| Code | Record           |
|------|------------------|
| 1    | File Header      |
| 5    | Batch Header     |
| 6    | Entry Detail     |
| 7    | Addenda          |
| 8    | Batch Control    |
| 9    | File Control     |

## Dialect differences to translate
| Element                     | PaymentCenter (CCB)            | ACH-Hub (MNB)                 | Action |
|-----------------------------|-------------------------------|-------------------------------|--------|
| Batch Header Company ID     | 6-char legacy key             | 10-char NACHA Company ID      | Remap via profile table |
| Company Entry Description   | free text, up to 10 chars     | controlled vocabulary         | Normalise |
| Effective Entry Date        | local date logic              | settlement-window aligned     | Recalculate |
| Field padding               | left-justified, space-padded  | right-justified for amounts   | Reformat |
| CTX addenda (820/SEC=CTX)   | structured remittance         | **mapping TBD**               | TBD — not yet specified |

## Pre-submission validation
Translated files must pass ACH-Hub structural validation (record counts, batch/file control totals,
94-char structure) BEFORE submission, to prevent "worked Friday, failed Monday" cutover surprises.
