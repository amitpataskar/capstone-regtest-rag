# -*- coding: utf-8 -*-
"""
fetch_corpus.py — Assemble the RegTest-RAG starter corpus from public, legally-usable sources.

All sources are US-government public-domain works or freely-published materials.
Run:  python scripts/fetch_corpus.py
Output: data/corpus/<source>/...  plus MANIFEST.md and LICENCES.md
"""
import os, json, urllib.request, urllib.error, datetime, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(ROOT, "data", "corpus")
UA = {"User-Agent": "Mozilla/5.0 (capstone RegTest-RAG corpus fetch; educational)"}
RESULTS = []

def fetch(url, outpath, source, licence, note=""):
    os.makedirs(os.path.dirname(outpath), exist_ok=True)
    if os.path.exists(outpath) and os.path.getsize(outpath) > 1024:
        n = os.path.getsize(outpath)
        RESULTS.append((source, os.path.relpath(outpath, ROOT), n, url, licence, "SKIP (exists)"))
        print("SKIP", outpath)
        return True
    last = ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
            with open(outpath, "wb") as f:
                f.write(data)
            RESULTS.append((source, os.path.relpath(outpath, ROOT), len(data), url, licence, "OK"))
            print("OK  ", len(data), outpath)
            return True
        except Exception as e:
            last = repr(e)
    RESULTS.append((source, os.path.relpath(outpath, ROOT), 0, url, licence, "FAIL: " + last))
    print("FAIL", url, last)
    return False

DATE = "2024-12-31"
PUB = "Public domain (US Government work)"

# 1) eCFR — authoritative regulation text (XML), part-filtered
ecfr = [
    ("1005", "Regulation E — Electronic Fund Transfers (12 CFR 1005)"),
    ("229",  "Regulation CC — Availability of Funds & Collection of Checks (12 CFR 229)"),
    ("210",  "Regulation J — Collection of Checks / Funds Transfers via Fedwire (12 CFR 210)"),
    ("1030", "Regulation DD — Truth in Savings (12 CFR 1030)"),
]
for part, desc in ecfr:
    url = f"https://www.ecfr.gov/api/versioner/v1/full/{DATE}/title-12.xml?part={part}"
    fetch(url, os.path.join(CORPUS, "ecfr", f"12CFR-part{part}.xml"), "eCFR", PUB, desc)

# 2) CFPB — Reg E with official interpretations (messy HTML, good for parsing stage)
cfpb_pages = {
    "reg-1005-index.html": "https://www.consumerfinance.gov/rules-policy/regulations/1005/",
    "reg-1005-3-coverage.html": "https://www.consumerfinance.gov/rules-policy/regulations/1005/3/",
    "reg-1005-6-liability.html": "https://www.consumerfinance.gov/rules-policy/regulations/1005/6/",
    "reg-1005-11-error-resolution.html": "https://www.consumerfinance.gov/rules-policy/regulations/1005/11/",
}
for name, url in cfpb_pages.items():
    fetch(url, os.path.join(CORPUS, "cfpb", name), "CFPB",
          "Public domain (US Government work)", "CFPB Reg E + official interpretations")

# 3) Federal Register — ACH-related rules & notices (JSON index + PDFs)
try:
    fr_api = ('https://www.federalregister.gov/api/v1/documents.json'
              '?per_page=20&order=newest'
              '&conditions[term]=%22automated%20clearing%20house%22'
              '&fields[]=document_number&fields[]=title&fields[]=publication_date'
              '&fields[]=pdf_url&fields[]=html_url&fields[]=type')
    req = urllib.request.Request(fr_api, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        fr = json.loads(r.read())
    os.makedirs(os.path.join(CORPUS, "federal_register"), exist_ok=True)
    with open(os.path.join(CORPUS, "federal_register", "_index.json"), "w", encoding="utf-8") as f:
        json.dump(fr, f, indent=2)
    got = 0
    for doc in fr.get("results", []):
        if got >= 8:
            break
        pdf = doc.get("pdf_url")
        dn = doc.get("document_number", "doc")
        if pdf:
            if fetch(pdf, os.path.join(CORPUS, "federal_register", f"{dn}.pdf"),
                     "Federal Register", PUB, doc.get("title", "")[:120]):
                got += 1
    print("Federal Register PDFs downloaded:", got)
except Exception as e:
    RESULTS.append(("Federal Register", "federal_register/", 0, fr_api, PUB, "FAIL: " + repr(e)))
    print("FR API FAIL", repr(e))

# 4) Federal Reserve Operating Circular 4 (ACH) — current effective version (eff. 2026-01-05)
# NOTE: frbservices.org date-stamps OC filenames; if this 404s, re-scrape the link from
# https://www.frbservices.org/resources/rules-regulations/operating-circulars.html
fetch("https://www.frbservices.org/binaries/content/assets/crsocms/resources/rules-regulations/010526-operating-circular-4.pdf",
      os.path.join(CORPUS, "fed_reserve", "operating-circular-4.pdf"),
      "Federal Reserve", "Public / Federal Reserve Financial Services terms",
      "Operating Circular 4 — ACH Items (effective 2026-01-05)")

# ---- write MANIFEST.md ----
os.makedirs(CORPUS, exist_ok=True)
ok = sum(1 for r in RESULTS if r[5].startswith(("OK", "SKIP")))
total_bytes = sum(r[2] for r in RESULTS)
with open(os.path.join(CORPUS, "MANIFEST.md"), "w", encoding="utf-8") as f:
    f.write("# RegTest-RAG Corpus Manifest\n\n")
    f.write(f"Generated: {datetime.date.today().isoformat()}  |  Files OK/SKIP: {ok}/{len(RESULTS)}  |  Total bytes: {total_bytes:,}\n\n")
    f.write("| Source | File | Bytes | Status | Licence | URL |\n")
    f.write("|---|---|---:|---|---|---|\n")
    for s, path, n, url, lic, status in RESULTS:
        f.write(f"| {s} | {path} | {n:,} | {status} | {lic} | {url} |\n")

# ---- write LICENCES.md ----
with open(os.path.join(CORPUS, "LICENCES.md"), "w", encoding="utf-8") as f:
    f.write("""# Corpus Licences & Provenance

All primary corpus content is either a US Government work (public domain, not subject to
copyright under 17 U.S.C. Sec. 105) or freely-published material used under its public terms.

| Source | Body | Status |
|---|---|---|
| eCFR (ecfr.gov) | US Government Publishing Office / NARA | Public domain |
| CFPB (consumerfinance.gov) | Consumer Financial Protection Bureau | Public domain (US Gov work) |
| Federal Register (federalregister.gov) | Office of the Federal Register | Public domain |
| Federal Reserve (frbservices.org) | Federal Reserve Financial Services | Public / FRFS terms |

EXCLUDED BY DESIGN: The NACHA Operating Rules & Guidelines book is copyrighted and paywalled,
and is deliberately NOT included. Only NACHA's freely-published public resources may be added
manually (see README) under NACHA's public terms.

No personally identifiable information (PII) is present. No employer/client confidential data
is used. Synthetic test records generated by the project are self-owned.
""")

print("\nDONE. OK/SKIP:", ok, "of", len(RESULTS), "| total bytes:", f"{total_bytes:,}")
