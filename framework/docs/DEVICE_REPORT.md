# Fleet account and configuration report

The Dispositivos page displays saved SQLite observations for the whole roster,
including devices without readings. Refreshing this report does not contact
Android. Search and filters affect the view; PDF and Excel include the complete
snapshot. Snapshots expire after one hour; at most six are retained in memory.

Email co-presence in Android does not establish social signup email. Social
profile matches use the latest observed profile per app/device; older profiles
remain in account history. Technical configuration matches are informational,
not proof of physical identity. Every observation retains its source and date.

Exports use existing local document runtimes, not newly installed packages.
Ignored config/report_runtime.local.json provides node, node_modules and python
paths. Node must provide @oai/artifact-tool; Python must provide reportlab.
Missing configuration produces an export error without breaking the report.
Temporary export files are private and removed after rendering. Never commit
the local configuration, SQLite, reports or previews.

Validation: 644 hermetic tests passed. Independent XLSX inspection confirmed
five sheets, 36 inventory rows, native profile hyperlinks, D7 frozen panes and
no formulas. PDF generated with embedded fonts; rendered pages were inspected.

## Account phone observations

Reader v2 and SQLite schema v3 collect dated account phone observations. The
explicit UI action is Leer telefono de la cuenta. The CLI accepts
--account-phone and optional --app x or --app tiktok. Extraction uses Android
UI hierarchy first, then local Windows OCR. No model training or cloud upload
is required. Migration backs up the private database before schema changes.
Navigate to the authenticated account information page, verify the own profile
before and after reading, and reject observations if attribution changes.

The metadata_phones table stores phone observations separately from device/SIM metadata, keyed by device,
app and account identifier. Preserve observed text, normalized full number when
unambiguous, completeness (full/masked), source, observation date and run ID.
Use explicit states for unread, blocked, no phone explicitly shown, masked and
full. Failure to find text must not mean no phone is linked. Never invent a
country code or reconstruct masked digits.

Stop at password, OTP, recovery or account-change screens. Read-only collection
does not include changing phone numbers or triggering verification messages.
Capture in memory, persist structured text only, and keep acquisition manual.
Android bidirectional formatting controls are removed without changing visible
digits or masks. Duplicate icon/caption labels on one clickable row are treated
as one action; genuinely different targets remain ambiguous.

Only equal, fully observed normalized numbers support a shared-phone finding.
Matching masked suffixes are partial coincidences requiring review. The UI and PDF include phone evidence below each social profile; Excel has
dedicated phone, date, source and prior-observation columns in Cuentas. Existing observations remain
historical when a later read fails.

Vendor references reviewed 2026-12-16:
- https://help.x.com/en/managing-your-account/how-to-update-your-account-phone-number
- https://ads.tiktok.com/business/library/TikTok_SMB_Creative_Playbook_Holiday_Edition.pdf

X documents account phone settings; TikTok's official illustrated guide shows
a masked phone field. Actual installed app routes and visibility still require
pilot validation. Acquisition is bounded to nine inspection steps, a 120-second
forward-navigation budget checked between operations, at most two attempts per
known navigation label, and a bounded return. Each
ADB/OCR call has its own timeout. The reader never taps phone editing controls,
submits credentials or requests verification messages. Failure to re-confirm the
same own profile on return discards the extracted value.

POST /api/device-metadata/{ref}/read accepts read_account_phone=true with the
existing action header and verified physical route. Optional phone_app selects
x or tiktok and is accepted only for an explicit phone read. GET report and metadata
remain SQLite-only. Generating reports never initiates phone collection.

## Physical validation, 2026-12-16

X: a complete international phone was read on the network-connected pilot and
the same own profile was confirmed on return. A second read initiated from the
UI button also succeeded and refreshed the saved report. TikTok: a masked phone
was read on another connected pilot after correcting clickable-row grouping
and invisible bidi control handling. Only the visible digits/masks were saved.
The preserved VPN pilot did not produce a confirmed phone reading. Another
TikTok pilot showed a permission decision prompt; it was not accepted.
No account settings, credentials, VPN profiles or permissions were changed.

654 hermetic tests passed, including migration/history, attribution rejection,
authentication gates, duplicate row captions, bidi formatting, explicit API
reads and complete-number-only cross detection. Both download controls were
verified in the live UI. Independent XLSX checks found five sheets, 36 devices,
full/masked phone states, native hyperlinks and no formulas. Style checks passed
with no violations; PDF phone pages were rendered and inspected. This is a
validated reader and pilot inventory, not a completed fleet phone census.

## Repeatable fleet census

Use scripts/inventory_device_accounts.py with --account-phone, --apps tiktok x
and --workers 2 against a private identity-verified route inventory. Each app
read is persisted immediately; private JSON progress is replaced atomically
after each device completes. A confirmed profile alone is not a successful
phone read. Do not accept permission, login or terms prompts as part of a census.

Before running, create a private SQLite backup. After completion, run
scripts/validate_phone_inventory.py with --results, --roster, --baseline and
--output paths. It checks unique per-device/app jobs, saved run references,
phone observation attribution, database integrity and preservation of historical
account/fact keys. It exports a private detailed CSV, effectiveness JSON and
PDF/Excel inventory with effectiveness by app. Full numbers remain complete;
source-masked numbers are marked partial without inventing hidden digits.

## Completed fleet census, 2026-12-16

Attempted both apps on 35 available devices out of the 36-device roster. All
70 device/app results and 93 physical reader attempts were reconciled to saved
SQLite runs. A private baseline backup and final backup passed integrity checks;
all 79 historical account keys and existing fact keys were preserved.

X yielded 24 complete phones (68.6% of 35 app attempts); TikTok yielded 12
source-masked phones (34.3%). Remaining results are explicitly pending, not
evidence of no linked number. Two complete-number groups span distinct accounts.
The program adds no phone masking and does not reconstruct masked digits.

A diagnostic found hidden zero-size X Posts tabs incorrectly excluding valid
owner headers. Ignoring zero-area boundaries recovered eight additional full
phones. A regression test guards this case; 657 hermetic tests passed.

Private evidence is under runs/phone-census-final-report/: effectiveness JSON,
detailed CSV, six-sheet Excel and PDF with effectiveness table. Independent
checks confirmed 36 roster rows, 24 complete and 12 partial latest account phone
entries, no workbook formulas, zero style violations and readable PDF pages.
The live UI showed 36 phone observations and two shared-number groups.

Pending X: four login requirements, five profile confirmations and two settings
reads. Pending TikTok: twelve terms notices, four permission decisions, three
profile confirmations, two settings reads, one authentication gate and one
failed return attribution. One disconnected roster device was not attempted.
No account, VPN or permission settings were changed.

## Simplified contact presentation, 2026-12-16

UI, PDF and Excel display observed email, account handles and phone values in
green. Missing phone values show No fue posible leer telefono asociado in red
(the rendered label includes the Spanish accent). Partial values remain marked
Parcial observado. Green means observed data, not ownership or signup linkage.

Configuration hashes, firmware build strings and technical-match findings are
hidden from presentation/export only. SQLite and the analytical API retain the
original facts. Excel has separate TikTok/X phone columns, readable wrapped
contact cells, filters and a short Dispositivos sheet. PDF focuses on account
crosses and contact inventory; the census report shrank from 14 to five pages.

Validated PDF and two Excel downloads from the live app buttons. The repeated
workbooks had identical values, 36 inventory rows, green/red fonts, wrapped
phone cells and no technical digests. Exporting created no new metadata runs or
phone observations. Independent PDF/Excel checks and workbook style checks
passed; 658 hermetic tests passed. Private revised census files are under
runs/phone-census-simple-report/.

Actual app download copies are under runs/reporte-cuentas-simplificado/
(inventario-cuentas.pdf and inventario-cuentas.xlsx). The app workbook has
five sheets; the optional census command additionally includes Efectividad.
Both expose the same saved contact inventory without re-reading devices.
