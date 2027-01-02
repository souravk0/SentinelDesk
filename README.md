# SentinelDesk

A defensive triage workspace for real public advisories. The catalog establishes exploitation in the wild, never a local incident. No model, live collection or authentication. Keep on loopback. Use only authorized real data, including for future training and evaluation. Never commit private telemetry, payloads, credentials or case records. AI-assisted implementation by Codex.

## Run locally

Use Python 3.12 in a virtual environment and Node 24 from this folder.

```sh
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn server:app
```

Open http://127.0.0.1:8000 and select Known, then a second record. Confirm the CVE and action change. Explore the API at /docs.

To test with the server running, in a second terminal run
```sh
python -m pip install playwright httpx
python -m playwright install chromium --only-shell
python smoke.py
```

## Day 1 · 27 December 2026

```mermaid
flowchart LR
  K[CISA KEV JSON] --> I[Python validator] --> S[Validated snapshot] --> C
  A[React inbox] -->|GET /api/inbox with optional status| B[FastAPI]
  B -->|Bound query| C[(SQLite)]
  C -->|Matching rows| B
  B -->|JSON| A
  A -->|Select a row| D[CISA action]
```

[CISA's official KEV mirror](https://github.com/cisagov/kev-data#licensing) permits public use under CC0. Snapshot 2026.12.23 contains 1,867 records, 366 known ransomware uses and 1,501 unknown. Unknown does not rule out use. Original SHA256 a3f9e35384b410faf0a31248ec922163be10495022af76ba2086c2890a20ca4b. The committed projection reproduces today's view. To refresh from the official mirror, run `python import_kev.py --download` and reload the inbox. For a trusted offline export use `python import_kev.py path/to/kev.json`. Local imports validate structure but cannot verify origin. The refresh command runs locally and writes no telemetry to GitHub.

### Evening update · 27 December 2026

```mermaid
flowchart LR
  A[CISA feed or file] --> B{Valid release and records?}
  B -->|Yes| C[Commit rows and metadata together]
  B -->|No| D[Keep rows and mark refresh failed]
  C --> E[(SQLite)]
  D --> E
  E --> F[FastAPI inbox] --> G[React summary and list]
```

The first run seeds the bundled release. Later starts reuse SQLite. The importer checks count, unique CVEs, text, status, release and addition dates. It rejects older releases. A failed download or invalid file updates only the status. Reload the page to see the latest attempt. The header counts the entire release separately from the filtered page. CISA dateAdded records inclusion in KEV, not when an incident occurred. Unknown ransomware use means the association is unconfirmed.

The API reads metadata and rows in one transaction so a concurrent refresh cannot mix versions. The original /api/alerts list remains available. The official download returned 1,867 records. Verified 25 visible rows, invalid input retention, restart and recovery with `python -m unittest -v`, the TypeScript build and browser checks at 1280 and 375 px.

## Interview walkthrough

Click Known. React asks FastAPI for advisories with documented ransomware use. FastAPI validates the filter and binds it to a SQLite query. The browser receives at most 25 rows. Clicking a row reuses the response, so there is no second network request. If a user changes filters quickly, cancelling the older request prevents a late response from showing the wrong list.

SQLite keeps this single-user app easy to run. SQLite retains the last validated release. The bundled JSON is the initial fallback. Persist future analyst notes separately so refreshing the catalog cannot erase them.

## Quality checklist for all 28 days

- Use descriptive names, consistent formatting and explicit types at boundaries. Give each function one job. Explain why a decision matters when the reason is easy to miss.
- Keep the architecture simple. Validate inputs, show recoverable errors and test failure paths.
- Run the build, relevant unit tests and browser flow before committing. Record failures and verification gaps.
- In each daily report, trace a user action through the diagram and code. Explain one trade-off, the real data source, the test evidence and what the result cannot establish.

## Daily plan · IST

Each day start from the last tested commit, run the app, test the new behavior and existing flows, then record results and changes to the diagram here. Use git log for hashes.

1. Dec 27 — Real KEV import, filters and actions
2. Dec 28 — Local import of authorized OS security event counts by hour and type, no identifiers or raw logs
3. Dec 29 — Explainable classification rules with boundary tests
4. Dec 30 — Group duplicate events with occurrence counts
5. Dec 31 — Product search and time filters
6. Jan 01 — Event and KEV volume dashboard
7. Jan 02 — Event history timeline
8. Jan 03 — Analyst sign-in and logout
9. Jan 04 — Role permissions for writes
10. Jan 05 — Open a case from an alert
11. Jan 06 — Link related alerts to cases
12. Jan 07 — Assign owners and view personal queues
13. Jan 08 — Case status transitions and validation
14. Jan 09 — Timestamped analyst notes
15. Jan 10 — Read-only audit history
16. Jan 11 — Evidence checklist per case
17. Jan 12 — Priority deadlines and overdue view
18. Jan 13 — Closure reasons and reopening
19. Jan 14 — False positive review queue
20. Jan 15 — Incident summary export
21. Jan 16 — Shift handoff view
22. Jan 17 — Saved analyst filters
23. Jan 18 — Keyboard triage controls
24. Jan 19 — Paginated inbox with indexed queries
25. Jan 20 — Schema migrations and backup verification
26. Jan 21 — Automated CI regression suite
27. Jan 22 — Guided review of a published KEV record
28. Jan 23 — Case replay view and portfolio walkthrough

## Day 2 · 28 December · Afternoon

Local imports accept only authorized hourly totals from one consistently scoped export stream. Keep the input outside the repository and outside the static directory. Do not provide raw logs. Run on loopback only. Anyone with local access to the service can see the summary. The database is local and unencrypted.

1. Prepare a plain ASCII CSV with the exact header `hour_utc,event_type,count`. Use unquoted values, one row per UTC hour and category. Use `YYYY-MM-DDTHH:00:00Z`, no future hours, and integer counts from 1 through 9,999,999. Allowed categories are `login_failure`, `login_success` and `account_lockout`, case insensitive. Maximum 10,000 rows and 512,000 bytes.
2. Run `python events.py /path/to/counts.csv --authorized` only with permission. The flag records your decision for this invocation. It cannot prove ownership. No file paths, raw logs or identifiers are saved by the importer.
3. Reload the inbox to see the total, group count and latest UTC hour. The read-only endpoint is `GET /api/events/summary`. An empty inbox means no counts have been imported. It says nothing about system safety.

```mermaid
flowchart LR
  A[Authorized aggregate CSV] --> B[Strict validation]
  B --> C[Single transaction in events.sqlite]
  C --> D[Summary API] --> E[React event panel]
  F[CISA refresh] --> G[kev.sqlite]
```

The hour and normalized category form a unique key. Duplicate keys within a file fail validation. Replaying the same export skips existing counts and preserves the review flag. A conflicting count rolls back the whole batch. Combine sources before export because SentinelDesk deliberately has no host identifier. The review queue below uses these same groups.

No authorized real event export was supplied. Isolated test fixtures exercised the CLI, refusal without authorization, replay, rollback, review persistence and summary after a CISA reimport and server restart. Four unit tests and the TypeScript build passed. Chromium checked empty and populated states at 375 and 1280 px.

### Evening · Filter and review

Open **Review hourly groups** after importing authorized counts. Filter by event type and optional full UTC hours. Both endpoints are inclusive. Groups appear newest first, ten at a time. Clear filters to start over. Save each decision before changing pages or filters.

```mermaid
flowchart LR
  A[React filters] --> B[GET /api/events] --> C[(events.sqlite)]
  C --> D[Hourly groups with notes]
  D --> E[Reviewed checkbox and preset note]
  E --> F[PUT /api/events/review] --> C
```

The review endpoint accepts an existing hour and event type, a strict boolean and a preset note or empty string. The server rejects arbitrary free text and extra fields. Saving updates the review flag and replaces the note in a single transaction. Repeating a save leaves one decision per group. Clear the checkbox to reopen a group. In this local single-user app the latest save wins. There is no identity verification or audit history yet. Keep the server on loopback.

Run `python -m pip install httpx` for the API tests and `python -m unittest -v`. Six tests passed, including invalid filters, unknown groups, repeated decisions and replay. Chromium checks at 375 and 1280 px confirmed filtering, saving and clearing filters. The saved decision survived a CLI reimport, CISA refresh and server restart. These checks used isolated test fixtures only. No live event source was available.

## Day 3 · 29 December · Afternoon

Open **Review hourly groups** to see each rule, version, reason and suggested review priority. With no authorized imports the panel stays empty. GET /api/events adds an assessment to each group. These labels help schedule human review. Incident severity remains Unknown in every case.

```mermaid
flowchart LR
  A[Hourly group] --> B[Look up successes in same UTC hour]
  B --> C[Classify with v1.0.0]
  C --> D[Priority and reason in API]
  D --> E[React review row]
```

| Rule | Review policy v1.0.0 |
| --- | --- |
| lockout-volume | Elevated at three or more lockout events per hour. Otherwise Routine. |
| failure-share | Elevated at ten or more failures and at least as many failures as successes in the same hour. Otherwise Routine when both counts are available. |
| missing-context | Unknown when the matching positive success count is missing. Absence cannot establish zero. |
| success-only | Unknown because the volume of successful logins alone provides insufficient context. |

These are initial engineering choices, without empirical calibration. The volume floor limits escalation from tiny samples. Comparing failures with successes tests the 50% share boundary without rounding. Lockouts get a separate rule because they can disrupt access. Counts do not measure distinct accounts. Neither Routine nor Unknown guarantees safety.

Classification runs on read, using the full hour even when the page filters out successes. Later imports may therefore change the assessment. Analyst notes and decisions remain independent. Bump the version when changing a rule. No model was trained.

Ten automated tests and the TypeScript build passed. At 375 and 1280 px Chromium verified the empty state, versioned explanations, missing context and filtered priorities. Only isolated event fixtures were available. Live accuracy remains unmeasured. The evening step will add priority-based queue navigation.

### Evening · Priority queue

Open **Review hourly groups**, choose **Pending** and **Priority first**. Elevated groups appear first, then Unknown so missing context stays visible, then Routine. Within each priority, newer hours come first and event type breaks ties. Newest first remains the default. Priority and review status are independent. Saving a decision removes the group from a filtered view when it no longer matches. Use Reviewed to reopen it.

```mermaid
flowchart LR
  A[UTC and category filters] --> B[Join same-hour context]
  B --> C[Apply v1.0.0 and select review status]
  C --> D[Filter and order all matches]
  D --> E[Return ten groups]
  E --> F[Save review and refresh affected view]
```

GET /api/events accepts optional priority (Elevated, Unknown or Routine), reviewed (true or false) and order (newest or priority). SQLite calls the same Python classifier used for the explanation. Sorting before pagination prevents older elevated groups from being hidden on later pages. Ranking evaluates the matching groups on each request, a trade-off for keeping new context current. No analyst decision changes the computed priority.

Twelve automated tests and the TypeScript build passed. Isolated Chromium checks at 375 and 1280 px covered the empty state, sorting across pages, filter reset to page one, saving and reopening. No real event export was available for accuracy or scale testing.

## Day 4 · 30 December · Afternoon

After an authorized import, open **Daily occurrences by event type**. The read-only endpoint `GET /api/events/occurrences?page=1` returns up to six groups ordered by newest UTC date then category. The scope is the same single aggregate stream used by the import command.

```mermaid
flowchart LR
  A[Validated export] --> B[Unique UTC hour and category]
  B --> C[Group by UTC day and category]
  C --> D[Sum counts and find first and last observed hours]
  D --> E[Page daily cards]
  B --> F[Independent hourly reviews]
```

The primary key protects against replaying a previously imported bucket. A conflicting count fails the batch. The daily view sums each accepted hourly count once. It counts observed hours separately, so gaps do not imply continuous activity or zero events. First and last seen describe hour starts only. Aggregates cannot identify duplicate raw events, individual accounts or separate incidents. An earlier hour arriving later updates the next read without copying notes or marking new hours reviewed.

Fifteen automated tests and the TypeScript build passed. In an isolated CLI check, fourteen hourly fixtures imported once and zero new rows appeared on replay. Chromium at 375 and 1280 px verified empty and populated views, retry, daily totals, first and last hours, pagination and access to hourly reviews. No live event export was available. The evening step will connect a daily card to its constituent hourly rows.

### Evening · Inspect a daily total

Select **Inspect hours** on a daily card. Each reported UTC hour shows its count, saved review decision, preset note and priority explanation. Missing hours stay absent. **Refresh hours** retrieves the latest saved state. A changed total triggers a warning. Save drafts before reloading the entire app.

```mermaid
flowchart LR
  A[Daily card] --> B[GET /api/events/occurrences/hours]
  B --> C[Match UTC day and category]
  C --> D[Join saved notes and same-hour success counts]
  D --> E[Show up to 24 hours and their sum]
```

The endpoint accepts day in YYYY-MM-DD format and event_type. One query reads the entire day because the unique hour/category key limits the result to 24 rows. The total and details use the same rows. The independent read-only panel preserves queue filters and unsaved drafts. Only the review queue can save decisions. Retry after a failed request, or check imports if there are no matching hours.

Seventeen tests and the TypeScript build passed. At 375 and 1280 px, Chromium checked the empty inbox, 24 hourly rows, retry, an empty response and preservation of a filter and an unsaved note. All event checks used isolated fixtures. No authorized live export was available.

## Day 5 · 31 December · Afternoon

Enter a vendor, product or combined phrase in **Vendor or product** and press Enter or Search. Choose a ransomware filter to narrow the results. Changing the search or status starts at page one. Clear search preserves the status. Use Previous results and Next results for pages of 25.

```mermaid
flowchart LR
  A[Search form and ransomware filter] --> B[GET /api/inbox]
  B --> C[Match vendor and product in SQLite]
  C --> D[Count matches and page by date added and CVE ID]
  D --> E[React list and advisory details]
```

The API accepts q up to 100 characters, optional status and a one-based page. Case folding and literal substring matching treat percent and underscore as ordinary characters. The count and results share one read transaction. Changing the filter cancels earlier requests. The original /api/alerts route remains available.

The bundled projection now includes CISA vendorProject from the same verified CC0 release. All 1,867 original records matched the other six fields. On older databases the migration fills vendors only for exact matches and flags gaps until a valid refresh. A failed refresh retains searchable records.

In release 2026.12.23, Microsoft returned 396 matches, 118 Known and 278 Unknown. The TypeScript build, 20 automated tests and Chromium at 375 and 1280 px passed. Checks included migration, filters, literal punctuation, page boundaries, empty results, request retry and clearing a search. Catalog addition date filters are the evening step.

### Evening · Inclusive CISA addition dates

Use **Start date** and **End date** to filter the date CISA added a vulnerability to KEV. This date says nothing about when a particular incident occurred. Either boundary may be blank. Equal dates select a single day. Dates apply immediately to the submitted search and reset pagination. **Clear dates** retains the vendor query and ransomware status. Review drafts remain in the separate events panel.

```mermaid
flowchart LR
  A[Vendor and status plus optional dates] --> B[Validate calendar dates and order]
  B --> C[Shared SQL conditions]
  C --> D[Count and fetch one page in one transaction]
  D --> E[Results and selected advisory]
```

GET /api/inbox accepts optional start and end in YYYY-MM-DD format. Omit unused bounds. Impossible dates, noncanonical strings and reversed ranges return HTTP 422. Canonical ISO date strings sort chronologically, so SQLite can compare them directly without timezone conversion. Both comparisons include equality.

In the December 23 snapshot, Microsoft with Known ransomware use returned 23 matches from 2023-01-01 through 2026-01-01. All 23 automated tests and the TypeScript build passed. Chromium at 375 and 1280 px checked page reset, equal dates, invalid and empty ranges, retry, clearing dates and preservation of an isolated unsaved review draft.

## Day 6 · 1 January 2027 · Afternoon

**Monthly KEV additions** counts vulnerabilities by the date CISA added them to the catalog. A listing is neither a local event nor a measurement of attack frequency. The panel uses the active vendor, product, ransomware and inclusive date filters across all matching pages. The first view shows up to six recent calendar months. Expand the table with the keyboard or pointer for the full filtered history.

```mermaid
flowchart LR
  A[Validated inbox filters] --> B[SQLite read transaction]
  B --> C[Group by addition month and ransomware status]
  B --> D[Fetch selected advisory page]
  C --> E[Fill quiet months and sum matches]
  E --> F[React table and bars]
  D --> G[Advisory list]
  H[Separate authorized events database] --> I[Local summary or no imports]
```

GET /api/inbox includes trends in descending month order. Each row gives its covered start and end, known and unknown ransomware counts. The date window is clipped to the earliest catalog addition and release date. Zero means no matching entries within the covered interval. Outside coverage the series is empty. Bars scale to the largest visible monthly total. Numeric headers and cells convey the data independently of color. Unknown means unconfirmed ransomware use.

The bundled December 23 release spans 62 months. December 1–23 contains 57 additions, one with known ransomware use and 56 unknown. All 26 automated tests passed, including reconciliation against the real catalog, leap day, filter combinations and page independence. TypeScript and Chromium checks passed at 375 and 1280 px, both without imports and with an isolated event fixture and draft. The evening step is a separate authorized event volume view that distinguishes missing hours from measured activity.

### Evening · Local event volume and coverage

With no authorized export, the local panel shows an empty state. For an authorized export containing explicitly measured zeros, use `python events.py /path/to/counts.csv --authorized --include-zeros`. Omit that flag for ordinary positive-only files. Never fill gaps with zeros. Reload and open **Event volume and reporting coverage**. Choose a UTC day and optionally one category. The initial selection is the most recent reported day.

```mermaid
flowchart LR
  A[Validated aggregate CSV] --> B[Positive hourly counts]
  A --> C[Explicit zero reports]
  B --> D[Combined SQLite view]
  C --> D
  D --> E[Group by UTC hour and count categories]
  E --> F[Accessible volume table]
  B --> G[Existing review queue]
```

GET /api/events/volume requires day in YYYY-MM-DD format through today. Optional event_type uses the importer categories. Each reported hour has at least one selected category present. Active hours are the subset with positive counts. Missing means no selected category reported, represented by null. Partial means only some categories reported. A zero in a partial hour describes reporting categories only. The total is null when no reports exist. Future hours are excluded and the current hour may still change.

A separate zero table preserves positive-only reviews and occurrence cards. Replays are skipped. Conflicting values roll back the entire batch. The existing v1 classifier still requires positive success context. This view measures imported counts and does not establish sensor uptime or distinguish absent exports from inactivity.

All 31 automated tests and the TypeScript build passed. Chromium at 375 and 1280 px checked no imports, zero-only and mixed input, missing hours, category selection, retry, invalid dates and existing catalog and review behavior. Only isolated fixtures were used for events. No live telemetry was available.

## Day 7 · 2 January 2027 · Afternoon

Open **Event volume and reporting coverage** after an authorized import. Choose a 7, 14 or 31-day window ending on a UTC day and optionally narrow the category. Select a day by keyboard or pointer to inspect its hours. The newest day appears first. Bars compare recorded counts against the largest visible total. Text shows coverage and pending positive hourly groups. Use **Refresh timeline** after saving a review.

```mermaid
flowchart LR
  A[UTC end date and window] --> B[Validate 1 to 31 days]
  B --> C[Read reports and review flags together]
  C --> D[Build daily summaries and hourly rows]
  D --> E[Select a day in React]
  E --> F[Hourly coverage and pending groups]
```

GET /api/events/history accepts end, days and optional event_type. One SQLite query joins positive and zero reports to saved review flags. The server fills absent hours with null, keeps explicit zeros and excludes future hours. A partial day or category can understate actual volume. Pending counts refer to review groups, not individual events. Selection uses the same response as the bars without changing the queue or its drafts. The original single-day route uses the same calculation.

All 33 automated tests and the TypeScript build passed. Chromium at 375 and 1280 px checked no imports, a year boundary, keyboard navigation, the 31-day view, missing and zero days, category filtering, retry and draft preservation. Event data was isolated to temporary test fixtures. No live export was available.
