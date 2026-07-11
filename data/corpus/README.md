# RegTest-RAG — Starter Corpus

Real, public, legally-usable US payments-regulation corpus for the capstone RAG knowledge base.
Assembled 2026-06-27 by `scripts/fetch_corpus.py` (re-runnable; idempotent — skips existing files).

All content is a US Government work (public domain) or freely-published material. See `LICENCES.md`
for provenance and `MANIFEST.md` for the per-file download log (sizes, URLs, status).

## What's here (17 files, ~9.5 MB)

```
data/corpus/
├── ecfr/                         Authoritative regulation text (XML, eCFR versioner API)
│   ├── 12CFR-part1005.xml        Regulation E — Electronic Fund Transfers (core ACH consumer rules)
│   ├── 12CFR-part229.xml         Regulation CC — Availability of Funds & Collection of Checks
│   ├── 12CFR-part210.xml         Regulation J — Collection of Checks / Fedwire funds transfers
│   └── 12CFR-part1030.xml        Regulation DD — Truth in Savings
├── cfpb/                         Reg E + official interpretations (messy HTML — good for parsing stage)
│   ├── reg-1005-index.html
│   ├── reg-1005-3-coverage.html
│   ├── reg-1005-6-liability.html
│   └── reg-1005-11-error-resolution.html
├── fed_reserve/
│   └── operating-circular-4.pdf  Federal Reserve Operating Circular 4 — ACH Items (eff. 2026-01-05)
├── federal_register/             8 recent ACH-related rules/notices (PDF) + _index.json
│   └── 2026-*.pdf
├── MANIFEST.md                   Download log (auto-generated)
├── LICENCES.md                   Provenance & licence statement (auto-generated)
└── README.md                     This file
```

## Why this mix
- **eCFR XML** = authoritative, clean-ish structured regulation (the grounding source of truth).
- **CFPB HTML** = the same rules wrapped in messy real-world HTML with official interpretations —
  exercises the parsing/cleansing stage in a way clean XML alone would not.
- **Fed OC4 (PDF)** = the operational ACH rules between banks and the Reserve Banks — a genuinely
  messy multi-section PDF (OCR/layout parsing).
- **Federal Register PDFs** = recent rule changes/notices — the "frequently-updated" dimension that
  motivates a RAG approach over static memorisation.

## Refreshing / extending
Re-run any time: `python scripts/fetch_corpus.py` (idempotent). To pull more Federal Register
documents, raise the cap in the script (currently 8).

## Optional manual additions (kept out of the auto-fetch on purpose)
- **NACHA free public resources** (Same Day ACH explainers, ACH primers) from nacha.org —
  add only NACHA's *freely-published* pages under their public terms. **Do NOT add the NACHA
  Operating Rules & Guidelines book** — it is copyrighted/paywalled and is excluded by design.
- **FFIEC BSA/AML Examination Manual** (ACH-relevant sections) from bsaaml.ffiec.gov — a multi-page
  web manual; download the specific section PDFs you want and drop them in `ffiec/`.

## Excluded by design
The NACHA Operating Rules book (copyrighted, paywalled). Using only public-domain government
sources + freely-published material keeps the data-provenance gate bulletproof.
```
