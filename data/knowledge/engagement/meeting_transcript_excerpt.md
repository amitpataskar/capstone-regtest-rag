# Meeting Excerpt (raw working-session notes — lightly cleaned)

[Transcript-style; informal, some redundancy and ambiguity on purpose.]

...ok so on the originator load, the daily limit, default is two-fifty for most but somebody said
small business is two hundred, we need to nail that down because the spec and the limits sheet don't
quite agree... right. And on returns, R01 R02 R03 all fine, but the unauthorised one, R10, what's the
window for the client to be told and what do we do, that's not written down anywhere yet... we should
spec that. NOCs, six banking days, that's standard, but remember on the old platform it auto-applied,
now it's pushed to the originator, clients will be surprised...

...same day windows, the three windows, 10:30, 2:45, 4:45, settlement one o'clock five o'clock six,
that's standard. The Sunday thing though — are CCB clients on Sunday processing at cutover or not? The
settlement spec says yes, but the cutover constraints say it's deferred. Conflicting. Park it.

...call-in ACH, the phone ones, the desk still keys those daily, but I don't see a spec covering the
control around that. Gap. Add it to the list. And the email confirmation the SFTP clients expect, we
need to confirm that survives day one...
