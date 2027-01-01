import { useEffect, useState } from "react";

type Volume = {
  hours: { hour: number; count: number | null; categories: number }[];
  expected_categories: number;
  reported: number;
  active: number;
  missing: number;
  partial: number;
  total: number | null;
  current_day: boolean;
};

export function EventVolume({ latest }: { latest: string }) {
  const [day, setDay] = useState(latest.slice(0, 10));
  const [category, setCategory] = useState("");
  const [volume, setVolume] = useState<Volume>();
  const [failed, setFailed] = useState(false);
  const [attempt, refresh] = useState(0);
  const today = new Date().toISOString().slice(0, 10);
  const invalid = !day || day.length !== 10 || day > today;

  useEffect(() => {
    setVolume(undefined);
    setFailed(false);
    if (invalid) return;
    const request = new AbortController();
    const params = new URLSearchParams({ day });
    if (category) params.set("event_type", category);
    fetch("/api/events/volume?" + params, {
      signal: request.signal,
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((data) => {
        if (!request.signal.aborted) setVolume(data);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, [day, category, attempt, invalid]);

  return (
    <details className="volume">
      <summary>Event volume and reporting coverage</summary>
      <div className="filters">
        <label>
          UTC day{" "}
          <input
            type="date"
            max={today}
            value={day}
            onChange={(e) => setDay(e.target.value)}
          />
        </label>
        <label>
          Volume category{" "}
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="">All categories</option>
            <option value="login_failure">Failed logins</option>
            <option value="login_success">Successful logins</option>
            <option value="account_lockout">Account lockouts</option>
          </select>
        </label>
      </div>
      {invalid ? (
        <p role="alert">Choose a valid UTC day through today.</p>
      ) : failed ? (
        <button onClick={() => refresh((n) => n + 1)}>
          Volume unavailable · Retry
        </button>
      ) : volume ? (
        <Coverage data={volume} />
      ) : (
        <p>Loading reports…</p>
      )}
    </details>
  );
}

function Coverage({ data }: { data: Volume }) {
  return (
    <>
      <p role="status">
        {data.total === null
          ? "No reports for this selection"
          : data.total.toLocaleString() + " recorded events"}
        {" · "}
        {data.reported} reported hours · {data.active} active · {data.missing}{" "}
        missing
      </p>
      <p>
        Reported hours include explicit zeros. Active hours have a positive
        count. Missing reports leave activity unknown.
      </p>
      {data.partial > 0 && (
        <p>
          Partial coverage in {data.partial} hours. Counts include only
          reporting categories.
        </p>
      )}
      {data.current_day && (
        <p>The current hour is incomplete. Future hours are excluded.</p>
      )}
      <div
        className="hour-scroll"
        tabIndex={0}
        role="region"
        aria-label="Hourly report table"
      >
        <table>
          <caption>Reports by UTC hour</caption>
          <thead>
            <tr>
              <th scope="col">Hour</th>
              <th scope="col">Categories</th>
              <th scope="col">Recorded</th>
            </tr>
          </thead>
          <tbody>
            {data.hours.map((row) => (
              <tr key={row.hour}>
                <th scope="row">{String(row.hour).padStart(2, "0")}:00</th>
                <td>
                  {row.categories} of {data.expected_categories}
                </td>
                <td>
                  {row.count === null ? "Missing" : row.count.toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
