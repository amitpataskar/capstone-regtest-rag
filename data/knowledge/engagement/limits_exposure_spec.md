# Limits & Exposure Specification

## Limit types
- **Daily limit** — maximum origination value per originator per processing day.
- **Aggregate exposure limit** — maximum outstanding unsettled value per originator.

## Defaults and configuration
- Standard originators: daily limit configured per profile.
- **Small-business originators: default daily limit $200,000** unless individually raised.
- Aggregate exposure limit is set per originator based on risk rating; no portfolio-wide cap.

## Enforcement (functional)
- A file that would breach a daily or aggregate limit is rejected with reason `LIMIT-EXCEEDED`.
- Limits are enforced at ACH-Hub during originator-level processing.
- CCB limits migrate from PaymentCenter; MNB limits are unchanged.

## Known coordination note
ACH-Hub originator limits and any upstream gateway limits operate independently — a file may pass
one check and fail the other. No coordinating layer exists at cutover.
