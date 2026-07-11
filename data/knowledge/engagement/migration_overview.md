# Project Horizon — ACH Migration Overview

**Status:** FICTIONAL engagement knowledge base (synthetic system-under-test specification). No real
bank, vendor, or client data. Entities are invented; ACH mechanics follow the real NACHA/Fed standard.

## The merger
- **Meridian National Bank (MNB)** — surviving / acquiring bank. Large, outsourced ACH operating model.
- **Cascade Community Bank (CCB)** — migrating bank. Smaller, in-house ACH, high-touch client service.
- **Cutover:** "Horizon Weekend" — a single big-bang conversion. All CCB ACH systems decommission.

## Mandate
"Convert first, transform later." Move CCB ACH onto MNB's platform with no change to MNB operations
and minimal change to the CCB client experience. No new product capability at cutover.

## What changes for CCB
- Core banking: LedgerPro -> CoreOne.
- ACH processing: PaymentCenter (in-house, file-by-file) -> ACH-Hub (outsourced, batched, no API).
- Sanctions/AML: CCB built-ins -> ScreenGuard (sanctions) + AlertWatch (AML).
- Settlement: manual import -> automated posting.
- Originator profiles, limits, and warehoused entries migrate into ACH-Hub.

## Top risks (functional + technical)
- Originator profile/limit migration accuracy (loaded before cutover; must be 100% correct).
- NACHA dialect differences between PaymentCenter and ACH-Hub file formats.
- Same-Day ACH window and Sunday-processing behaviour changes for CCB clients.
- Returns / NOC routing parity; consumer error-resolution (Reg E) timing.
- Reconciliation: submitted vs settled, and processed vs screened.
