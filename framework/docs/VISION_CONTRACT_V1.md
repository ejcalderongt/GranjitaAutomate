# Visible UI contract v1

The selected experiment uses gpt-4o-mini, strict Structured Outputs, mandatory
boolean captcha, softblock and logged_out fields, and per-field confidence
in the range 0.01 to 1. The few-shot example is illustrative; positive controls
must also be detected before accepting a candidate.

Flags concern visible interface elements. They cannot certify hidden account,
server or authentication state. Confidence is self-reported and uncalibrated.
An unassessable screenshot sets evaluable=false and blocks the consumer.
A non-feed screenshot also blocks admission. No null-to-false conversion exists.
Truncation, refusal, malformed fields and missing usage block the diagnostic.
An ended live broadcast or replay button alone is not an account restriction.
Positive controls include a visible restriction, a puzzle challenge, and any
captured real challenge used in the private audit.

The implementation is in core/vision_contract.py. The read-only diagnostic
is scripts/validar_vision_v1.py. Its only hardware commands are inventory reads
and screenshots through verified Panda bindings. It exposes phases A, B, C, D.
It has no gesture or application-launch operation.

Each request is logged under a private runs/ directory. The complete API
response and usage are persisted before parsing, along with the schema,
prompt text, image path, image hash and evaluation. Retries are disabled.
Existing evidence is never replaced and the per-branch limit is three.
The original run and original diagnostic are preserved.
For a fresh hardware recheck after operator intervention, select an unused
`--iteration 2` or `--iteration 3`. Each capture batch has its own directory.
Reusing an occupied iteration is rejected before inventory or screenshot calls.

Phase A compares the nullable baseline, mandatory fields plus a complete
example, and an observation-first prompt. Phase B compares clean archived
frames with labeled synthetic challenge controls. Phase C evaluates ten new
hardware screenshots. Phase D requires C to pass, verifies 34 physical
identities, and stops on the first blocking observation or unverifiable cost.
Its inventory includes unprocessed devices when a batch stops early.

Run commands from the framework root, using the private report directory:

```powershell
.\.venv\Scripts\python.exe -m scripts.validar_vision_v1 --phase A --report runs/<report>
.\.venv\Scripts\python.exe -m scripts.validar_vision_v1 --phase B --report runs/<report>
.\.venv\Scripts\python.exe -m scripts.validar_vision_v1 --phase C --report runs/<report>
.\.venv\Scripts\python.exe -m scripts.validar_vision_v1 --phase D --report runs/<report>
```

For the interrupted 34-plate audit, run
`python -m scripts.reanudar_vision_d --report runs/<report>`.
It verifies the saved physical roster and the hashes of the 11 accepted
captures before resuming at p12. D0 requires TikTok foreground, a visible feed
with declared confidence above 0.5, and clear incident flags. It can launch
TikTok from an identified foreground app, within three observations per plate.
Challenges, a system screen, or a non-feed screen inside TikTok stop the batch
for operator review. The report retains the preparation actions and usage.

E requires a separate authorization for the resumed run after D passes.
The authorized maximum for E is one swipe per verified plate, with no retry.

API contract reference:
https://developers.openai.com/api/docs/guides/structured-outputs

### D0+ loading screens

A visible loading screen is classified as CARGA. With a valid response,
confirmed usage, positive screen confidence above the admission threshold,
and all three incident flags false, D0 waits five seconds and recaptures.
The three-capture limit includes the initial observation. Persistent loading
is recorded as NO_VERIFICABLE and stops D. No gestures are sent.

For the pending p31-p34 pass, p31 waits ten seconds before each of up to
three captures. Persistent loading is marked NO_VERIFICABLE_PERSISTENTE.
The remaining plates use standard D0+. A failed plate is recorded before
continuing to the next identity. No gestures are sent.

### D0+ app readiness audit

The old D0+ checked foreground, then captured and called Vision before
attempting app launch. Launch depended on the resulting classification,
and its two-second wait had no independent stability check. The native
scroll path does not use D0+.

D0+ now resolves and launches the installed TikTok launcher activity when
a known foreground package differs. It waits four seconds by default
(--app-wait-seconds), then confirms TikTok foreground twice, one second
apart, with a physical identity check. Foreground and identity are checked
again around the Panda capture. Three unsuccessful readiness attempts
produce NO_VERIFICABLE_APP. A known loading screen gets bounded recaptures.
Visual admission still requires FEED and the existing Vision contract.

T1-T4 passed locally, including no capture or Vision after a failed gate.
T4 covers D0+ isolation. The separate native scroll executor was not changed.

Physical check: tile 04 opened TikTok from the Android launcher on the
first attempt. Rechecking the same device while TikTok was open did not
relaunch it. The screenshot shows the For You feed. A preceding attempt
reached the app but Panda did not confirm its capture. The audited retry
captured by ADB. Both checks sent zero scrolls and zero Vision requests.
Private evidence: runs/d0_app_20261116T195246Z/result.json and tiktok.png.
