# Operator proxy launch fix - 2026-12-02

Active code: C:/dev/Framwork/framework/scripts/operator_worker.py.
Read-only ADB inspection confirmed com.scheler.superproxy is installed and
resolves to .activity.MainActivity; the old com.superproxy has no activity.
The worker now uses the installed package name.

An isolated launcher invocation returned code 0 and Events injected: 1.
This proves command acceptance, not foreground state, VPN connectivity,
feed readiness or social interactions. No warming, Vision, like or comment
was executed for this fix.

ADB failures now report safe bounded categories: unavailable device, missing
launcher, timeout or generic command failure. Raw output and command arguments
are not exposed in UI or audit. Failures still stop before the next app.

Regression checks cover package, fail-closed behavior, output redaction,
timeout and success. Run python scripts/run_tests.py from framework.
The first full run encountered an unrelated device_map save error; all 18
map tests passed in isolation. Full verification was repeated.

Final validation: 576 tests passed (32.252 seconds). The earlier map error
did not reproduce on the second complete run. Evidence remains private in
framework/runs/operator-proxy-fix-tests.log (not committed).

