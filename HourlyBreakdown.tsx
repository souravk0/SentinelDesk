import { useEffect, useState } from "react";

type Hour = {
  hour_utc: string;
  count: number;
  reviewed: boolean;
  note: string;
  assessment: { priority: string; reason: string };
};
type Breakdown = { hours: Hour[]; total: number };
type Props = { day: string; category: string; expectedTotal: number };

export function HourlyBreakdown({ day, category, expectedTotal }: Props) {
  const [data, setData] = useState<Breakdown>();
  const [failed, setFailed] = useState(false);
  const [attempt, refresh] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    const query = new URLSearchParams({ day, event_type: category });
    setData(undefined);
    setFailed(false);
    fetch("/api/events/occurrences/hours?" + query, {
      signal: request.signal,
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((result: Breakdown) => {
        if (!request.signal.aborted) setData(result);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, [day, category, attempt]);

  if (!failed && !data) return <p>Loading hours…</p>;
  return (
    <div className="breakdown">
      <button onClick={() => refresh((n) => n + 1)}>
        {failed ? "Retry hours" : "Refresh hours"}
      </button>
      {failed ? (
        <p role="alert">Hourly details unavailable. Your reviews are unchanged.</p>
      ) : !data?.hours.length ? (
        <p>No matching hours. Refresh the daily list after checking imports.</p>
      ) : (
        <>
          <p>{data.total.toLocaleString()} occurrences · Saved reviews at last fetch</p>
          {data.total !== expectedTotal && (
            <p role="alert">The daily card is out of date. Save drafts before reloading.</p>
          )}
          {data.hours.map((hour) => (
            <div className="hour" key={hour.hour_utc}>
              <strong>{hour.hour_utc.slice(11, 16)} UTC · Count {hour.count}</strong>
              <p>{hour.reviewed ? "Reviewed" : "Pending"} · {hour.note || "No note"}</p>
              <p>Review priority · {hour.assessment.priority}</p>
              <p>{hour.assessment.reason}</p>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
