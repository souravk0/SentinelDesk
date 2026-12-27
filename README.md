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
python -m pip install playwright
python -m playwright install chromium --only-shell
python smoke.py
```

## Day 1 · 27 December 2026

```mermaid
flowchart LR
  K[CISA KEV JSON] --> I[Python validator] --> S[Six-field snapshot] --> C
  A[React inbox] -->|GET /api/alerts with optional status| B[FastAPI]
  B -->|Bound query| C[(SQLite)]
  C -->|Matching rows| B
  B -->|JSON| A
  A -->|Select a row| D[CISA action]
```

[CISA's official KEV mirror](https://github.com/cisagov/kev-data#licensing) permits public use under CC0. Snapshot 2026.12.23 contains 1,867 records, 366 known ransomware uses and 1,501 unknown. Unknown does not rule out use. Original SHA256 a3f9e35384b410faf0a31248ec922163be10495022af76ba2086c2890a20ca4b. The committed projection reproduces today's view. To refresh from the evolving mirror, stop the app, run these commands, then restart.

```sh
curl -fsSL https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json -o ../kev.json
python import_kev.py ../kev.json
```

The importer checks counts, unique CVE IDs, dates, statuses and text before replacing the snapshot. It cannot authenticate arbitrary files. Use the official source only. On startup server.py refreshes only the SQLite catalog cache. FastAPI rejects unsupported statuses and returns the latest 25 matches. React cancels stale requests when you change filters and displays details from the selected row.

Verified the import, TypeScript build and Chromium at 1280 and 375 px including selection, filters, invalid query rejection and retry after a failed request.

## Interview walkthrough

Click Known. React asks FastAPI for advisories with documented ransomware use. FastAPI validates the filter and binds it to a SQLite query. The browser receives at most 25 rows. Clicking a row reuses the response, so there is no second network request. If a user changes filters quickly, cancelling the older request prevents a late response from showing the wrong list.

SQLite keeps this single-user app easy to run. The JSON snapshot remains the source of truth, so rebuilding the cache is safe. Persist future analyst notes separately so refreshing the catalog cannot erase them.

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
