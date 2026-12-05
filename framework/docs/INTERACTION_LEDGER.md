# Interaction ledger - 2026-12-02

## Verified initial storage

The private operator_events table held timestamp, serial, action, outcome,
target and run_id. Initial inspection found one comment_text event, no
non-null targets and no post description, URL or ID columns. Historical
completed inputs visible at implementation: two likes and one comment.
These are attempts; publication was never independently confirmed.

## Panel

Open http://127.0.0.1:8765/#interacciones. Search comment text, description,
author, post ID or plate. Filter dates (Guatemala), exact plate, action,
result and identified/missing post link. Queries use bounded keyset pages
of 50 rows, a 300 ms search debounce, stale-response cancellation and a
five-second refresh only while the first page is visible. Summaries cover
all filtered rows, not just the visible page. They show known publications,
missing links, failed attempts and repeated identical comments for the same
known post. Repetition does not mean duplicate publication was confirmed.

Detail shows run ID, attempt ID, observed author/description/post link,
planned comment text and execution state. No comment text is interpreted
as HTML. Post links must be canonical HTTPS TikTok video URLs.

## New private records and compatibility

operator_interactions is an additive table in data/operator_audit.sqlite,
created transactionally on the first new attempt, with date/device indexes.
Original operator_events rows are preserved. The ledger is written before
input, including the exact planned comment string; completion/failure updates
the same attempt. Interrupted attempts stay unconfirmed. There is no state
that asserts a published comment or confirmed like.

Old completed inputs are exposed through a read-only compatibility query.
An old comment_text is joined only between start and finish for the same
run/device; old metadata is not invented. Structured/legacy duplicates are
excluded. Reading the panel never writes to the database.

## Identification limits

The current UI XML supplies post metadata only when recognized explicit
resource fields exist. It never derives the author from arbitrary @mentions
or treats a caption hash as a post ID. Conflicting candidate post fields
remain unidentified. Only explicit current-video/share-link fields can
supply canonical links. No profile navigation, share action or extra AI call
is performed to obtain links. Raw screenshots/UI dumps are not retained.

A read-only physical sample during this change returned readable XML, but
its video fields contained no exposed author, description or link. Thus real
post identification is still unverified; missing fields are shown honestly.
Supporting other TikTok layouts requires a separately verified field mapping.

## Reproduce validation

- python scripts/run_tests.py
- python scripts/verify_interaction_panel.py

The browser check uses a temporary synthetic database, no devices and no
external traffic. It verifies search, filters, empty results, paging, detail,
text safety and mobile overflow. Screenshots and logs remain private in runs/.
The real journal read returned 3 completed input attempts, one comment text,
and zero identified posts in 1.61 ms on this small local dataset. This is not
a large-dataset performance guarantee.
