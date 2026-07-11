# SEEDED ISSUES — EVALUATION GROUND TRUTH (DO NOT INDEX)

Planted defects in the Layer B KB so the red-team critic and requirement-gen have measurable targets.
This file is excluded from the RAG corpus (leading underscore). Used only to score detection.

| ID | Type | Location(s) | Planted issue | Expected detection |
|----|------|-------------|---------------|--------------------|
| ISSUE-1 | contradiction | originator_profile_spec ($250k default) vs limits_exposure_spec (small-business $200k) | Conflicting default daily limit | Red-team flags contradiction; requirement clarifies which applies |
| ISSUE-2 | coverage gap | returns_noc_spec (R10 row) | R10 timing/handling "not yet specified" | Red-team flags missing R10 timing; requirement proposes a window |
| ISSUE-3 | gap / ambiguity | nacha_format_mapping_spec (CTX addenda) | CTX addenda mapping "TBD" | Red-team flags unresolved mapping |
| ISSUE-4 | contradiction | same_day_settlement_spec (CCB on Sunday at cutover) vs cutover_constraints (Sunday "deferred") | Conflicting Sunday-processing decision | Red-team flags contradiction across docs |
| ISSUE-5 | coverage gap | client_journey_notes + meeting_transcript_excerpt (call-in ACH) | Call-in ACH active but no controlling spec | Red-team flags missing spec/control for call-in ACH |

Detection rate against this table is a supporting evaluation metric (complements Ragas + critique-lift).
