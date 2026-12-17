# SFA rollout to awake devices

## Current policy - supersedes the historical rollout below

Updated and physically verified 2026-12-16: the operator corrected the scope to
install the SFA client everywhere, but configure credentials only on three
explicitly selected devices. Only the pilot is selected so far; the other two
must not be guessed or configured automatically. No fleet-wide credential import.

The reset removed SFA app data/profiles and always-on selection on 34 available
devices, retained the client, and installed the same verified official client on
three previously missing devices. Independent checks confirmed 35 clients, one
active service/always-on selection (the preserved pilot), 34 DNS successes outside
the pilot, 35 identity rechecks and 34 catalog flags cleared. Pilot configuration
file hash, settings and service state matched the pre-reset snapshot. One absent
device remains unverified. No other proxy application's data was cleared.

Private evidence: runs/sfa-reset-verification-2026-12-16.json. The reproducible
operator-only tool is scripts/reset_sfa_profiles.py; it requires --execute,
an explicit private inventory and --keep-ref. Protected targets receive no
commands from the reset worker. It clears only SFA data, removes recognized
SFA import copies in our namespace, and keeps the APK installed. Physical
identity is checked before mutation and after completion.

The provider package was exhausted before this reset. The preserved pilot's
configuration is intact; this does not mean its provider egress is working.
See NETWORK_DIAGNOSIS_2026_12_16.md for that separate finding.

## Pilot network verification - 2026-12-17 (Guatemala)

A residential order created a separate resource. The previous resource still
reported ACTIVE with used bandwidth equal to total. The saved pilot account
matched the exhausted resource. Both Android DNS tests, both default-network
HTTPS checks and both local SOCKS HTTPS checks failed before the change.

The replacement came with separate provider credentials and HTTP selected.
After switching that resource to SOCKS5, the existing Spain routing template
and the new authentication pair passed controller HTTPS and two country
lookups. Only the authorized pilot was updated. ADB server assignment had
changed, so the stored transport was rechecked against the salted device
identity. Imported a new local SFA profile, removed its temporary download,
restarted SFA, and preserved the old profile for rollback. Both Android DNS
checks and all four HTTPS checks passed afterwards. ipwho.is and ipinfo.io
reported ES for both observed Android exits. This is a point-in-time check.

For a repeat check, use scripts/diagnose_device_network.py with --skip-java,
--workers 1, --inventory pointing to the verified single-device private list
and a fresh --output file. Never use an old fleet inventory to update profiles.
Private local evidence is under sessions/sfa-analu/. No account identifiers,
addresses, credentials, screen captures or device files belong in Git.

## Data budget sample

Measure on one verified pilot. Capture monotonic uptime and tun0 byte counters
from /proc/net/dev immediately before and after each interval. Compare with
sing-box dashboard totals. On this build the two tunnel directions closely
mirrored each other. The single RX delta was about 166 MB for a session with
about 155 MB of SFA payload. Summing both counters would overstate use.
The provider meter had not refreshed. Treat local numbers as approximations
including background traffic and prefetch, not billing records.

With an open feed and about six seconds per scroll, 12 TikTok gestures used
23.42 MB. Nine intervals had both moving imagery and active audio. These
are possible partial plays. Visual changes cannot prove unique or completed
videos. A stalled photo sequence and incomplete trials were excluded.
Two X samples of 12 feed scrolls with UI content changes used 3.45 and
16.19 MB. Four separate X post detail visits including verified return to
the feed used 13.81 MB over 43 seconds. No likes or replies were sent.
These were measurement probes, not acceptance tests of the operator worker.

For each activity divide total sampled MB by measured units. Use decimal GB.
Subtract an optional reserve from the package before dividing by the average
cost. A 20% planning reserve is illustrative. For mixed use weight scroll
costs by gesture share and add the per-visit cost times expected X visits.
Private interactive report: runs/rendimiento-5gb-20261217/proyeccion.html.

## Historical deployment

Verified 2026-12-14, America/Guatemala.

## Authorization and target selection

The operator requested installing and running SFA on every currently awake
device, leaving the selection of three devices for a later step. The operator
explicitly confirmed the new Android VPN permission for all 32 awake targets.
Identity was checked against the live dashboard reference using the physical
serial and the existing private identity salt. Two additional ADB-connected
devices were asleep and were excluded.

## Applied configuration

- Official SFA 1.14.9 arm64 installed on all 32 targets.
- Imported private AGX-ES profile with authenticated SOCKS5, TUN, and DNS over
  HTTPS through the provider. No direct fallback is configured in this profile.
- Granted ACTIVATE_VPN and selected SFA as Android always-on VPN. Existing
  SuperProxy credentials were not edited. On the pilot, the old always-on
  selection prevented preparing SFA until the selection was changed.
- The block-connections-without-VPN switch was not enabled. No claim of leak
  protection or UDP coverage is made by these connectivity checks.
- The device catalog was updated only after verifying actual configuration,
  the foreground VPN service, and the local core listener. The catalog flag
  means configured; it is not a continuous network-health measurement.

## Verification

The final state check confirmed 32 awake, 32 SFA always-on selections, 32
foreground VPN services, 32 core listeners and 32 catalog updates. Direct
HTTPS requests through each device's default network returned public exit
IPs located in ES by GeoIP. No explicit HTTP or SOCKS proxy was passed to
these verification requests, so they exercise the installed Android VPN.

The initial Java probes passed on 19 targets. Several Java processes exited
137, and SFA logs also showed SOCKS5 request-rejected code 1. Native probes
with controller-resolved destination DNS recovered more targets. The final
two required reconnecting their tunnels before passing. This is a successful
point-in-time check, not proof of sustained stability or unique exit IPs.
The exact cause of the intermittent provider rejections remains unconfirmed.

Private evidence is in sessions/sfa-rollout/: inventory.json, installed.json,
prepared.json, verification.json, final-state.json, extra-inventory.json and
concurrency.json. These include private device references and observed IPs
and must not be committed.

## Reproduce the network check

Build the small Android probe using the already installed JDK and SDK:

```powershell
.\scripts\Build-VpnEgressProbe.ps1
.\.venv\Scripts\python.exe scripts/verify_sfa_rollout.py --workers 1 --native-probe tools/sing-box/sing-box
```

The verifier reads the private, previously authorized awake inventory. It
rechecks identity, checks the service, uploads a hash-verified probe, performs
a bounded HTTPS request and removes the temporary probe. It does not start,
stop, install or configure a VPN. The native fallback uses only a direct
outbound through the Android default network, with controller-provided DNS
bootstrap for the fixed HTTPS hostname. This fallback does not test Android
DNS resolution. TLS certificate and hostname verification remain enabled.

Use --retry-failed to preserve successful observations and retest failures;
timestamps and per-attempt data must be interpreted accordingly. Use
--update-catalog only when catalog writes are authorized. Existing private
inventories do not authorize future deployment to newly awake devices.

The official Android binary and APK are stored under tools/sing-box/, excluded
from Git. No credentials, APKs, binary files, private inventories or logs are
part of the code backup.

Validation: the probe build script completed successfully and the hermetic framework suite passed all 605 tests after the final verifier changes.
