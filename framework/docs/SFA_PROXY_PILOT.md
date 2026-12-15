# SFA residential proxy pilot

Verified 2026-12-14, America/Guatemala.

The operator-authorized target was identified from the live dashboard and its
ADB transport and hardware serial were checked before installation. Private
identifiers and connection credentials remain in local evidence only.

Installed the official SFA 1.14.9 arm64 APK, previously checked against the
GitHub release SHA-256. Imported local profile AGX-ES, with TUN input,
authenticated SOCKS5 output, DNS-over-HTTPS routed through the provider and
no direct fallback outbound. The standalone core needs the gateway resolved
by the controller before generating its temporary profile.

One real HTTPS request from the target through the standalone Android core
returned a public exit IP. Two independent GeoIP services, ipwho.is and
ipinfo.io, both identified that IP as Madrid, ES. A subsequent HTTPS attempt
failed with RemoteProtocolError: stability has not been established.

SFA reported Missing VPN permission. No new VPN permission was accepted and
the device-wide VPN was not activated while operator confirmation was pending.
Do not mark this as application-wide VPN verification in the dashboard.

Private evidence: sessions/sfa-analu/verification.json. The local imported
profile and the controller copy contain secrets and must not be committed.
The original SuperProxy profile was not deleted or changed. No other target
device was configured in this pilot.

Next: accept the VPN permission after operator confirmation, validate an
HTTPS request from an ordinary browser on the target, verify GeoIP for that
observed IP, and record whether SFA remains running. A successful core-only
test does not establish UDP support, DNS isolation or VPN leak protection.
