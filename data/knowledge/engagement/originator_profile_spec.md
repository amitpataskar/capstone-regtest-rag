# Originator Profile Specification

Defines the originator master data loaded into ACH-Hub before Horizon Weekend.

## Required fields (per originator)
| Field                  | Notes |
|------------------------|-------|
| Company ID             | 10-character NACHA Company Identification. CCB legacy 6-char originator key MUST be mapped to a new 10-char Company ID. |
| Company Name           | As registered. |
| Authorised SEC codes   | PPD and CCD authorised by default. Any other SEC code (e.g. WEB, TEL, CTX) must be explicitly authorised or is rejected. |
| Settlement account     | Linked CoreOne account for debits/credits. |
| Daily limit            | Default **$250,000** per originator unless a custom limit is configured. |
| Pre-funding flag       | Whether entries require funded balance before processing. |
| Status                 | active / suspended. |

## Validation rules (functional)
- An originator cannot be activated without a valid Company ID, name, >=1 authorised SEC code, and a settlement account.
- Entries with an SEC code not on the authorised list are rejected with reason `UNAUTH-SEC`.
- CCB originators carry a `legacy_key` attribute for traceability after Company ID remapping.

## Source systems for migration
- CCB: PaymentCenter originator records + branch-maintained spreadsheets.
- MNB: existing ACH-Hub profiles (unchanged).
