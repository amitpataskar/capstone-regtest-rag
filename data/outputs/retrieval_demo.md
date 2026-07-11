# Retrieval Demo - Reranker Uplift (headline metric #1)

Queries: 15 | top_k=20 -> rerank_top_n=6
Embedding: BAAI/bge-small-en-v1.5 | Reranker: BAAI/bge-reranker-base

| Query | Gold | Track | Vector rank | Reranked rank | Top reranked source |
|---|---|---|---:|---:|---|
| What are the Same-Day ACH submission deadlines and settlement times? | same_day_settlement | both | 1 | 1 | engagement: same_day_settlement_spec |
| When must an originator act on a Notification of Change (NOC)? | returns_noc_spec | both | 1 | 1 | engagement: returns_noc_spec |
| What is the consumer error resolution timing under Regulation E? | 1005 | both | 1 | 1 | CFPB Reg E (reg-1005-11-error-resolution) |
| What is the default daily limit configured for an originator? | originator_profile_spec | both | 3 | 3 | engagement: limits_exposure_spec |
| How is a return with code R10 handled? | returns_noc_spec | both | 1 | 1 | engagement: returns_noc_spec |
| Which SEC codes are authorised by default for an originator? | originator_profile_spec | both | 1 | 1 | engagement: originator_profile_spec |
| What funds availability rules apply to deposited checks? | 229 | both | 1 | 1 | eCFR 12 CFR Part 229 (Reg CC) |
| How does CCB settlement posting change at cutover? | same_day_settlement | both | 1 | 1 | engagement: same_day_settlement_spec |
| A receiving bank tells us the account number on file is wrong - how long do we have to fix our records? | returns_noc_spec | both | - | - | eCFR 12 CFR Part 1005 (Reg E) |
| A customer says a debit on their statement was never approved - what must the bank do and by when? | 1005 | both | 1 | 3 | eCFR 12 CFR Part 229 (Reg CC) |
| Can a payroll batch be submitted in the afternoon and still pay out today? | same_day_settlement | both | - | 5 | eCFR 12 CFR Part 210 (Reg J) |
| What must be set up before a new company can start sending ACH files? | originator_profile_spec | both | - | 2 | Fed Operating Circular 4 (ACH) |
| Why might a perfectly valid file be blocked because the company sent too much money this week? | limits_exposure_spec | both | - | 6 | eCFR 12 CFR Part 1005 (Reg E) |
| When must an originator act on a Notification of Change (NOC)? | returns_noc_spec | techno-functional | 1 | 1 | engagement: returns_noc_spec |
| What are the error resolution obligations for electronic fund transfers? | 1005 | regulatory | 1 | 1 | eCFR 12 CFR Part 1005 (Reg E) |

**MRR vector-only (baseline): 0.689**
**MRR with cross-encoder rerank: 0.702**
**Reranker uplift: +0.013 (+2%)**

_rank 1 = gold source retrieved first; '-' = not in top-n_