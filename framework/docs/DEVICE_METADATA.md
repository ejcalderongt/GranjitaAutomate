# Persistent device metadata

Verified 2026-12-14 in the active framework at C:/dev/Framwork/framework.
The Devices view includes a panel below the live device list. Selecting a plate
or using Consultar guardado reads SQLite only. There is no periodic Android
metadata query. Leer dispositivo ahora is an explicit read operation.

## Data and provenance

Private storage: data/device_metadata.sqlite, schema user_version=2. This is
an owned database, separate from historical inventory databases. Never commit it.
Back up this database privately with SQLite backup before moving the installation.
The installation's private PANDA_DEVICE_SALT must also survive a move: device
references are derived from the physical serial and that salt.

- metadata_accounts: device_ref, app, identifier, profile_url, linked_email,
  link_state, state, source, first_seen, last_seen, run_id and present.
- metadata_facts: latest allowlisted technical facts, observed_at and run_id.
- metadata_runs: timestamped status, reader_version and structured observations.
  History retains the facts and accounts observed in each read.
- metadata_screens: device_ref, observed_at, run_id and structured OCR observations.
  No image is stored. Migration from v1 backs up the owned database first.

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
is checked again after capture. XML uses a unique temporary Android file because
some builds acknowledge /dev/tty without returning any XML. The reader removes
that file in a finally block. XML is decoded as UTF-8 and never stored locally.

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
Without --own-profile the CLI does not navigate social apps. Console output
excludes account values and OCR text.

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

## Explicit screen-to-text module (2026-12-14)

Leer pantalla actual a texto sends extract_screen_text=true to the same explicit
read endpoint. The CLI offers --screen-text. The current foreground must be a
supported TikTok, X or Gmail package. No apps are opened and no account is changed.
Physical identity and foreground package are checked around the read; a switch
discards the observation. This does not prove the exact page stayed unchanged.

Android PNG is captured using exec-out screencap -p and streamed in memory to
Windows.Media.Ocr through scripts/Read-ScreenText.ps1. The local Windows OCR
engine and es-MX recognizer were available on the operating host. No dependency
was installed, no cloud service receives the image, and no image file is written.
Other Windows hosts need an installed OCR language. Failures preserve older data.

core/screen_text.py validates image dimensions/size and returns text and language.
The database stores text, source app/package, engine, language, candidate handles,
emails and explicit profile URLs. Candidates remain unverified and never update
confirmed account records or linked_email. OCR does not supply a confidence
score; confidence is null rather than an invented percentage. Exact spelling,
ownership and signup email must be confirmed independently.

The panel shows the latest stored text plus earlier reads, using textContent.
GET requests and UI refreshes do not capture screens. Capturing is deliberate:
select the correct plate, show the desired app screen and press the screen-text
button. Private OCR text and backups are excluded from Git with the database.

Validation: actual local OCR recognized a generated profile-text image. Six new
hermetic tests cover candidate isolation, package switches, unsupported screens,
schema-v1 migration, invalid images and email/handle separation; the complete
suite initially passed 619 tests. The endpoint test verifies OCR request
forwarding and persisted text. Real screen-to-text validation on 2026-12-16 read
the X feed and then the own profile of an operator-selected device. The profile
read produced 391 text characters, plus a separately verified structured X
handle. The mention detected on the feed was not assigned as the account owner.

## Optional own-profile navigation

Ir a mi perfil y leer explicitly requests navigate_own_profile=true, which also
enables structured profile reading and OCR. The CLI equivalent is --own-profile.
The already-open foreground app must be TikTok or X. At most two taps are allowed,
using unique enabled controls from the current XML hierarchy: TikTok Profile tab,
or X navigation drawer and then Profile. English and Spanish labels are supported.
Coordinates are derived from verified control bounds, not fixed screen positions.
The reader rechecks physical identity and foreground package before each tap.
An Edit profile control and a unique handle must confirm the resulting profile;
otherwise capture stops and the panel requests manual navigation. No accounts
are switched and no social actions are performed. Unknown layouts are not guessed.

Navigation was verified on X in Spanish on 2026-12-16; TikTok navigation has fixture
coverage and remains unverified in a live session. Screen text remains a candidate
observation, while the structured own-profile adapter can establish its handle.
The X variant Mostrar panel de navegacion and UTF-8 decoding were required on the
tested Android build. Cached route availability is cleared at panel startup until
a fresh inventory completes, matching the API's existing freshness requirement.

Final verification 2026-12-16: 623 hermetic tests passed and JavaScript syntax
checked. The complete action was also invoked through the live panel: X own
profile, structured handle and screen OCR all reported read, and 392 characters
were saved and displayed as text. Reloading saved observations did not take a
new screenshot. The owned schema-v1 database migrated with a private backup.

## Explicit multi-device inventory

scripts/inventory_device_accounts.py opens only requested installed TikTok/X
apps, resolves an allowlisted launcher component, checks the actual foreground,
and then requests own-profile navigation, structured reading and local OCR.
The caller supplies a fresh private verified inventory; historical IP alone is
insufficient because physical identity is checked for each app and around reads.
Two workers maximum operate on distinct devices; apps on one device are serial.
The operator should keep social workers idle during this explicit inventory.

```powershell
.\.venv\Scripts\python.exe scripts/inventory_device_accounts.py --inventory runs/<private-inventory>.json --output runs/<private-results>.json --apps tiktok x --workers 2
```

The inventory array contains ref, adb, port and optional loopback host. Output is
a private incremental JSON report of app outcomes and run IDs, without OCR text
or account identifiers. SQLite contains the actual observations. Failed identity
checks record only failed attempts and never attribute account data. Pending is
distinct from verified and failed; no placeholder is promoted to an account.

Startup animation can make UIAutomator temporarily unavailable. Hierarchy reads
retry once with a compressed dump. A bounded TikTok OCR fallback locates only a
unique Profile label in the lower right navigation area, using word rectangles
returned by local Windows OCR. Terms, login, human verification and permission
prompts stop navigation. Terms are not accepted and accounts are not signed in.
If navigation cannot establish ownership, OCR text is still stored with context
current_screen, and all candidates remain unverified. Only confirmed own profiles
get context own_profile. The UI distinguishes these contexts and shows pending
reasons in the account rows and read history.

New TikTok layouts can replace Edit profile with an own-profile menu and Create
a Story or Add short bio controls. The reader requires both owner controls, the
selected Profile tab and a unique handle. X attribution uses the header above
the Posts tab to exclude handles in reposts; multiple header handles remain
ambiguous. A recognized X subscription offer can be closed with one Back action,
without subscribing, before the usual maximum two navigation taps.

## Fleet validation 2026-12-16

The explicit inventory covered 35 currently available identity-verified devices;
one absent device was excluded. All 35 have stored Google accounts and technical
facts (36 Google account-device records); 33 have local OCR observations.
X accounts were confirmed on 26 devices, including the previously validated
pilot. TikTok accounts were confirmed on 16 devices with the new-layout reader.
One confirmed X identifier appears on two devices; it is a shared profile, not
two unique accounts. No device alias was changed to match its social account.

Latest pending outcomes: X has 9 devices (4 require login, 2 did not confirm app
foreground, 3 have an unconfirmed own profile). TikTok has 19 (11 require terms
review, 2 require a permission decision, 3 did not confirm foreground and 3 have
an unconfirmed profile). These outcomes are incomplete observations, not proof
that an account is absent. Credentials, terms and permissions were not changed.

Reconciliation verified every latest run ID, confirmed-account observation and
successful OCR record; no inconsistencies were found. SQLite integrity_check
returned ok. The final hermetic suite passed 631 tests; JavaScript syntax passed.
The live panel was checked for both a confirmed TikTok profile and a pending
terms screen, including its reason in the account table.

Private review artifacts are under runs/: inventario-cuentas-2026-12-16.csv and
inventario-cuentas-validacion-2026-12-16.json. CSV distinguishes confirmed values,
unverified OCR candidates, timestamps, reasons and profiles shared across plates.
It includes the unavailable device with no new read. Account strings beginning
with Excel formula prefixes are escaped. These files, all batch reports and the
database remain excluded from Git and need private backup.

## Account phone reader (2026-12-16)

See [DEVICE_REPORT.md](DEVICE_REPORT.md) for explicit account-settings phone
reading, schema v3, attribution checks, masked data and PDF/Excel integration.
