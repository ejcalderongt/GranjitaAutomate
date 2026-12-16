# Device network diagnosis and subsequent configuration correction

Observed 2026-12-16. Account identifiers, IPs and credentials are private and
excluded from this document and Git.

## Before removal

All 35 available device identities were verified. Nineteen had active SFA VPN
services/listeners but failed both pinned-destination HTTPS and HTTPS through
the local SOCKS listener. Android DNS resolution also failed on those devices.
Sixteen passed HTTPS and returned the same public egress IP as the controller,
without an active SFA service. Thirty-two had SFA selected as always-on, but
only 19 services were running; three had no always-on selection. Lockdown was
disabled on the 32 configured devices, allowing local-network egress when SFA
was inactive. VPN configured in the catalog was not proof of a running tunnel.

The provider API reported total bandwidth 5 GB, used bandwidth 5 GB and automatic
extension disabled. The saved profile's credentials matched the API and verified
password template. An independent controller request through the same upstream
was rejected too. The upstream gateway still matched its current DNS address.
This isolates the primary failure upstream of Android: exhausted package traffic,
not simply MTU, the local monitor, or Android DNS. DNS was routed through the same
unavailable proxy. Active status of a proxy resource does not imply traffic remains.

Java app_process probes exited 137 on the two pilot devices. Those Java failures
were not treated as evidence of absent internet: independent native HTTPS tests
were used. ICMP to a literal public IP could pass even when proxy HTTPS failed.
The monitor's 19 failed states agreed with independent transport tests here.

The deployed architecture was app -> device SFA TUN -> provider SOCKS -> internet.
Each configured device held its own imported profile credentials. The controller
was not the proxy relay. Local loopback mixed port 17891 belonged to each phone;
sample routing tables showed TUN plus the LAN router, or only the LAN router on
an unproxied device. Global Android HTTP proxy was unset on all 35 devices.

## Evidence and reproduction

scripts/diagnose_device_network.py accepts a fresh private identity-bound
inventory, verifies SHA-256 of the existing official native binary and probe,
uploads temporary files, tests fixed public HTTPS targets and removes its files.
Pinned controller-resolved destination addresses retain TLS hostname/certificate
verification. This tests transport separately from Android DNS; it does not prove
ordinary app DNS works. --skip-java avoids the unsuitable Java probe when needed.
Remote timeout bounds the actual probe process, not only the ADB client.
No VPN, DNS, routing or provider settings are changed by this diagnostic tool.

Private pre-reset evidence: runs/network-diagnosis-2026-12-16.json,
runs/network-service-state-2026-12-16.json,
runs/provider-network-status-2026-12-16.json and
runs/diagnostico-red-2026-12-16.csv. Provider reference:
https://docs.proxy-cheap.com/ (GET /proxies, read-only).

## Superseding operator decision

The operator then required client-only installation on the fleet and credentials
on at most three explicitly selected devices. Only the pilot remains selected.
The authorized reset removed SFA configuration from the other 34 available
devices and retained/installed the client on all 35. The 34 regained Android DNS
resolution. The pilot was preserved and its package traffic remains exhausted.
One unavailable device could not be checked. See SFA_ROLLOUT.md for the current
policy; the pre-reset counts above must not be presented as the current state.

Future selection of the other two devices requires an explicit operator choice.
Replenishing or purchasing traffic and enabling stronger network blocking are
separate operations; neither was performed as part of diagnosis/reset.
