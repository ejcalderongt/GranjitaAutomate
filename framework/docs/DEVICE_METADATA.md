# Persistent device metadata

Verified 2026-12-14 in the active framework at C:/dev/Framwork/framework.
The Devices view includes a panel below the live device list. Selecting a plate
or using Consultar guardado reads SQLite only. There is no periodic Android
metadata query. Leer dispositivo ahora is an explicit read operation.

## Data and provenance

Private storage: data/device_metadata.sqlite, schema user_version=1. This is
an owned database, separate from historical inventory databases. Never commit it.
Back up this database privately with SQLite backup before moving the installation.
The installation's private PANDA_DEVICE_SALT must also survive a move: device
references are derived from the physical serial and that salt.

- metadata_accounts: device_ref, app, identifier, profile_url, linked_email,
  link_state, state, source, first_seen, last_seen, run_id and present.
- metadata_facts: latest allowlisted technical facts, observed_at and run_id.
- metadata_runs: timestamped status, reader_version and structured observations.
  History retains the facts and accounts observed in each read.

Multiple Google accounts are supported. Android Google accounts are device
context; they do not prove which email registered a TikTok or X account.
linked_email remains unknown until an independent adapter can establish it.
A failed read preserves previous observations and their verification dates.
A successful authoritative Google read marks absent accounts as no longer present.
Social observations are historical sightings, not an exhaustive account inventory.
The panel flags observations older than 24 hours; it does not refresh them itself.

## Reader contract and extension

core/device_metadata_reader.py exposes AndroidMetadataReader.collect with a
verified device ref, canonical physical serial, ADB transport, port and optional
visible flag. Physical identity is checked before and after collection. Commands
are fixed, bounded and restricted to local ADB servers. No arbitrary shell input.
Output contains status, per-part results, structured accounts and facts.
Raw dumps, tokens, credentials and exception text are not persisted.

Google collection parses active AccountManager accounts, excluding history.
Fingerprint facts include model, manufacturer, build, Android version, security
patch, ABI, locale and timezone. observed_config_sha256 detects changes in those
facts; it is not a unique physical identifier or a spoofing mechanism.

The optional visible-profile adapter never opens apps or switches accounts.
It requires a foreground TikTok/X own-profile screen, an Edit profile control
and a unique valid handle. TikTok also requires the selected Profile tab.
Ambiguous screens and feed mentions do not create account records. The foreground
is checked again after capture. XML is parsed without saving the raw hierarchy.

Future modules should implement independent parts with explicit sources and
verification timestamps. Preserve unknown values and distinguish observed facts,
declared values and inferred values. Add schema migrations for new persisted
fields rather than changing old rows silently. New readers need fixture tests
for missing permissions, account changes and ambiguous screens.

## API and CLI

GET /api/device-metadata?ref=<device_ref> reads saved data only, with no-store.
POST /api/device-metadata/<device_ref>/read requires X-Lab-Action:
device-metadata and a JSON include_visible_profile boolean, false by default.
It checks fresh monitor identity/routes and rejects concurrent reads or
active social workers. It saves a read result before returning the updated view.
Panda association is not required when the current monitor has independently
verified the physical ADB route. That route stays in memory, is never accepted
from the browser, and is rechecked by the reader before and after collection.
A historical IP alone is insufficient. Connection status and per-part results
are displayed separately from saved observations; unavailable routes disable
the read button while saved data remains accessible.

From the framework root:

```powershell
.\.venv\Scripts\python.exe scripts/read_device_metadata.py --inventory <private-inventory.json>
```

The private inventory is an array of verified ref, adb and port values. Native
ADB path comes from config/native_dependencies.local.json and the private salt
from .env. Add --visible-profile only when an own profile is already visible.
The CLI does not navigate social apps. Console output excludes account values.

## Validation and remaining scope

613 hermetic tests passed, including eight metadata tests. JavaScript syntax
checks passed. Initial explicit collection persisted 33 Google accounts and
technical facts for 32 devices. The live panel successfully refreshed one device
through its manual button and displayed the new saved timestamp. TikTok/X
parsers have fixture coverage; actual social handles remain unverified until
their own-profile screens are available. No signup-email relationship is inferred.

Useful next modules: compare technical facts between reads, track account
changes, and add independently verified social registration emails. Any scheduled
collection should be explicit and opt-in, not tied to UI status polling.
