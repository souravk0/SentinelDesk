import { EventVolume } from "./EventVolume";
import { Occurrences } from "./Occurrences";
import { ReviewQueue } from "./ReviewQueue";
import { useEffect, useState } from "react";

type Summary = {
  buckets: number;
  total: number;
  latest: string | null;
  latest_report: string | null;
};

export function EventSummary() {
  const [summary, setSummary] = useState<Summary>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    fetch("/api/events/summary", { signal: request.signal, cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then(setSummary)
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, []);

  return (
    <div className="events" aria-live="polite">
      <strong>Local security events</strong>
      {failed ? (
        <p>Summary unavailable. Reload to retry.</p>
      ) : !summary ? (
        <p>Loading event counts…</p>
      ) : summary.buckets ? (
        <p>
          {summary.total.toLocaleString()} events · {summary.buckets} hourly
          groups · Latest active hour {summary.latest}
        </p>
      ) : summary.latest_report ? (
        <p>Only explicit zero counts imported. Other hours remain unknown.</p>
      ) : (
        <p>No authorized counts imported. See the README for local import.</p>
      )}
      {summary?.latest_report && <EventVolume latest={summary.latest_report} />}
      {summary?.buckets ? <Occurrences /> : null}
      {summary?.buckets ? <ReviewQueue /> : null}
    </div>
  );
}
