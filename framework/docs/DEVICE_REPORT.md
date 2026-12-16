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

## Planned account phone observations

The current reader and schema do not collect account-linked phone numbers.
Reuse identity-guarded Android UI hierarchy extraction first, and local Windows
OCR as fallback. A trained vision model is not needed for the initial pilot.
Navigate to the authenticated account information page, verify the own profile
before and after reading, and reject observations if attribution changes.

Record phone observations separately from device/SIM metadata, keyed by device,
app and account identifier. Preserve observed text, normalized full number when
unambiguous, completeness (full/masked), source, observation date and run ID.
Use explicit states for unread, blocked, no phone explicitly shown, masked and
full. Failure to find text must not mean no phone is linked. Never invent a
country code or reconstruct masked digits.

Stop at password, OTP, recovery or account-change screens. Read-only collection
does not include changing phone numbers or triggering verification messages.
Capture in memory, persist structured text only, and keep acquisition manual.

Only equal, fully observed normalized numbers support a shared-phone finding.
Matching masked suffixes are partial coincidences requiring review. Add separate
TikTok/X phone columns, evidence state and dates to UI, PDF and Excel after a
real pilot validates navigation and attribution. Existing observations remain
historical when a later read fails.

Vendor references reviewed 2026-12-16:
- https://help.x.com/en/managing-your-account/how-to-update-your-account-phone-number
- https://ads.tiktok.com/business/library/TikTok_SMB_Creative_Playbook_Holiday_Edition.pdf

X documents account phone settings; TikTok's official illustrated guide shows
a masked phone field. Actual installed app routes and visibility still require
pilot validation. No phone extraction or account-setting changes were executed
as part of this analysis.
