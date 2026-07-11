# Client Journey Notes (working notes — CCB)

Rough notes from CCB relationship + ops walkthroughs. Not a formal spec. CCB is high-touch.

- Most CCB commercial clients submit ACH files via FileDrop SFTP. Ops reviews the file, emails the
  client a confirmation (item count, dollar total, batch count), client confirms, THEN it's released.
  Clients expect that email confirmation — losing it would be a visible change.
- Some clients phone in ACH instructions (call-in ACH). The desk keys them. This still happens daily.
- A handful of "hold-harmless" direct-send clients are auto-processed without the email step.
- Consumer ACH disputes come in by phone/branch; ops opens an error-resolution case. Clients expect
  provisional credit quickly.
- High-value clients have named contacts and bespoke handling; each needs an individual cutover plan.
- Concern raised repeatedly: "will the client see the same confirmation and the same timing after
  cutover?" Answer not fully nailed down.
