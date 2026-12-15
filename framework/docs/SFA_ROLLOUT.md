# SFA rollout to awake devices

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
