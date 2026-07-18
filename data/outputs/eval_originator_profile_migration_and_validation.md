# Evaluation Report - Originator profile migration and validation

Nets: deterministic traceability | blind LLM-judge | human calibration

## 1. Citation traceability (deterministic, target >= 90%)
- **original**: 13/15 artifacts fully traceable (**87%**) | citations: 18/18 resolve to indexed chunks, 16/18 quote-verbatim
- **refined**: 15/15 artifacts fully traceable (**100%**) | citations: 31/31 resolve to indexed chunks, 26/31 quote-verbatim

## 2. LLM-judge groundedness (blind; hallucination target <= 5%)
- **original**: mean groundedness **0.533** (15 judged) | verdicts {'grounded': 8, 'ungrounded': 7} | ungrounded rate **46.7%** | any-unsupported-claim rate 46.7%
- **refined**: mean groundedness **0.287** (15 judged) | verdicts {'partially_grounded': 2, 'ungrounded': 10, 'grounded': 3} | ungrounded rate **66.7%** | any-unsupported-claim rate 80.0%
- **Judge-measured lift from red-teaming: -0.246** (independent of the critic's own scores)

## 3. Human calibration of the judge
- Pending: fill human_review CSV and re-run --stage human, then --stage report
