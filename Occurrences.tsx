import { HourlyBreakdown } from "./HourlyBreakdown";
import { useEffect, useState } from "react";

type DailyGroup = {
  day_utc: string;
  event_type: string;
  occurrences: number;
  observed_hours: number;
  first_seen_hour: string;
  last_seen_hour: string;
};

type Result = { items: DailyGroup[]; more: boolean };

function DailyCard({ group }: { group: DailyGroup }) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <strong>{group.event_type.replaceAll("_", " ")}</strong>
      <p>{group.day_utc} UTC</p>
      <b>{group.occurrences.toLocaleString()} occurrences</b>
      <p>Hours with data · {group.observed_hours}</p>
      <p>
        First seen {group.first_seen_hour.slice(11, 16)} · Last seen{" "}
        {group.last_seen_hour.slice(11, 16)}
      </p>
      <button aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Hide hours" : "Inspect hours"}
      </button>
      {open && (
        <HourlyBreakdown day={group.day_utc} category={group.event_type} expectedTotal={group.occurrences} />
      )}
    </li>
  );
}

export function Occurrences() {
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<Result>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setResult(undefined);
    setFailed(false);
    fetch("/api/events/occurrences?page=" + page, {
      signal: request.signal,
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((data: Result) => {
        if (!request.signal.aborted) setResult(data);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, [page, attempt]);

  return (
    <details className="occurrences">
      <summary>Daily occurrences by event type</summary>
      <p>
        First and last seen show the start of each observed UTC hour.
        Gaps have no reported count. Reviews stay with individual hours.
      </p>
      {failed ? (
        <button onClick={() => setAttempt((n) => n + 1)}>Daily counts unavailable · Retry</button>
      ) : !result ? (
        <p>Loading daily counts…</p>
      ) : (
        <>
          {!result.items.length && <p>No daily groups on this page.</p>}
          <ul>
            {result.items.map((group) => (
              <DailyCard key={group.day_utc + group.event_type} group={group} />
            ))}
          </ul>
          <div className="filters">
            <button disabled={page === 1} onClick={() => setPage(page - 1)}>Previous groups</button>
            Page {page}
            <button disabled={!result.more} onClick={() => setPage(page + 1)}>More groups</button>
          </div>
        </>
      )}
    </details>
  );
}
