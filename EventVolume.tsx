import { useEffect, useState } from "react";

type Volume = {
  day: string;
  pending: number;
  hours: {
    hour: number;
    count: number | null;
    categories: number;
    pending: number;
  }[];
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
  const [period, setPeriod] = useState("7");
  const [history, setHistory] = useState<Volume[]>();
  const [selected, select] = useState("");
  const volume =
    history?.find((row) => row.day === selected) ?? history?.at(-1);
  const [failed, setFailed] = useState(false);
  const [attempt, refresh] = useState(0);
  const today = new Date().toISOString().slice(0, 10);
  const invalid = !day || day.length !== 10 || day > today;

  useEffect(() => {
    setHistory(undefined);
    setFailed(false);
    if (invalid) return;
    const request = new AbortController();
    const params = new URLSearchParams({ end: day, days: period });
    if (category) params.set("event_type", category);
    fetch("/api/events/history?" + params, {
      signal: request.signal,
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((data) => {
        if (!request.signal.aborted) setHistory(data);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, [day, category, period, attempt, invalid]);

  return (
    <details className="volume">
      <summary>Event volume and reporting coverage</summary>
      <div className="filters">
        <label>
          Through UTC day{" "}
          <input
            type="date"
            max={today}
            value={day}
            onChange={(e) => {
              setDay(e.target.value);
              select("");
            }}
          />
        </label>
        <label>
          History window
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {["7", "14", "31"].map((n) => (
              <option key={n} value={n}>
                {n} days
              </option>
            ))}
          </select>
        </label>
        <button onClick={() => refresh((n) => n + 1)}>Refresh timeline</button>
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
      ) : volume && history ? (
        <>
          <Timeline rows={history} selected={volume.day} select={select} />
          <h3>Hourly detail · {volume.day} UTC</h3>
          <Coverage data={volume} />
        </>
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
              <th scope="col">Pending</th>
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
                <td>{row.count === null ? "—" : row.pending}</td>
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

type TimelineProps = {
  rows: Volume[];
  selected: string;
  select: (day: string) => void;
};

function Timeline({ rows, selected, select }: TimelineProps) {
  const peak = Math.max(1, ...rows.map((row) => row.total ?? 0));
  return (
    <div className="history" role="group" aria-label="Daily event history">
      <p>
        Select a UTC date for hourly detail. Bars compare recorded counts across
        this window. Pending counts are saved hourly groups awaiting review.
        Refresh after saving a review.
      </p>
      <div className="history-days">
        {rows.slice().reverse().map((row) => (
          <button
            key={row.day}
            aria-pressed={selected === row.day}
            onClick={() => select(row.day)}
          >
            <strong>{row.day}</strong>
            <span>
              {row.total === null
                ? "No reports"
                : row.total.toLocaleString() + " recorded"}
            </span>
            <span className="history-track" aria-hidden="true">
              {row.total !== null && (
                <i style={{ width: (100 * row.total) / peak + "%" }} />
              )}
            </span>
            <span>
              {row.reported}/{row.hours.length} hours reported · {row.partial}{" "}
              partial
              {row.total !== null && " · " + row.pending + " pending"}
              {row.current_day && " · In progress"}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
