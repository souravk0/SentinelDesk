import { useEffect, useState } from "react";

type Group = {
  hour_utc: string;
  event_type: string;
  count: number;
  reviewed: boolean;
  note: string;
  assessment: {
    priority: "Elevated" | "Routine" | "Unknown";
    rule: string;
    version: string;
    reason: string;
    incident_severity: string;
  };
};
type Page = { items: Group[]; more: boolean };
const categories = ["login_failure", "login_success", "account_lockout"];

function ReviewRow({
  group,
  onSaved,
}: {
  group: Group;
  onSaved: (reviewed: boolean) => void;
}) {
  const [reviewed, setReviewed] = useState(group.reviewed);
  const [note, setNote] = useState(group.note);
  const [message, setMessage] = useState("");
  const saving = message === "Saving…";

  async function save() {
    setMessage("Saving…");
    try {
      const { hour_utc, event_type } = group;
      const response = await fetch("/api/events/review", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hour_utc, event_type, reviewed, note }),
      });
      if (!response.ok) throw Error();
      setMessage("Saved");
      onSaved(reviewed);
    } catch {
      setMessage("Save failed. Try again.");
    }
  }

  return (
    <fieldset disabled={saving} onChange={() => setMessage("Unsaved")}>
      <legend>
        {group.hour_utc.slice(0, 13).replace("T", " ")}:00 UTC ·{" "}
        {group.event_type.replaceAll("_", " ")} · {group.count}
      </legend>
      <div className="assessment">
        <strong>Review priority · {group.assessment.priority}</strong>
        <p>{group.assessment.reason}</p>
        <small>
          {group.assessment.rule} v{group.assessment.version} · Incident
          severity {group.assessment.incident_severity}
        </small>
      </div>
      <label>
        <input
          type="checkbox"
          checked={reviewed}
          onChange={(e) => setReviewed(e.target.checked)}
        />{" "}
        Reviewed
      </label>
      <label>
        Note{" "}
        <select value={note} onChange={(e) => setNote(e.target.value)}>
          <option value="">No note</option>
          {["Expected activity", "Monitor trend", "Needs follow-up"].map(
            (text) => (
              <option key={text}>{text}</option>
            ),
          )}
        </select>
      </label>
      <button onClick={save}>Save review</button>
      <span role="status">{message}</span>
    </fieldset>
  );
}

const defaults = {
  start: "",
  end: "",
  event_type: "",
  priority: "",
  reviewed: "",
  order: "newest",
};

export function ReviewQueue() {
  const [filters, setFilters] = useState(defaults);
  const [revision, refresh] = useState(0);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Page>();
  const [error, setError] = useState("");
  const invalid = Boolean(
    filters.start && filters.end && filters.start > filters.end,
  );

  function change(key: keyof typeof filters, value: string) {
    setOffset(0);
    setPage(undefined);
    setFilters({ ...filters, [key]: value });
  }

  useEffect(() => {
    setError("");
    if (invalid) return;
    const request = new AbortController();
    const query = new URLSearchParams({ offset: String(offset) });
    for (const [key, value] of Object.entries(filters)) {
      if (value)
        query.set(
          key,
          key === "start" || key === "end" ? value + ":00Z" : value,
        );
    }
    fetch("/api/events?" + query, { signal: request.signal, cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((data) => {
        if (request.signal.aborted) return;
        if (!data.items.length && offset > 0) {
          setOffset(offset - 10);
          return;
        }
        setPage(data);
      })
      .catch(() => {
        if (!request.signal.aborted)
          setError("Check the UTC hours or reload to retry.");
      });
    return () => request.abort();
  }, [filters, offset, invalid, revision]);

  return (
    <details>
      <summary>Review hourly groups</summary>
      <p>
        Both UTC hours are included. Save changes before switching pages or
        filters.
      </p>
      <div className="filters">
        <label>
          Priority
          <select
            value={filters.priority}
            onChange={(e) => change("priority", e.target.value)}
          >
            <option value="">All priorities</option>
            {["Elevated", "Unknown", "Routine"].map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label>
          Review status
          <select
            value={filters.reviewed}
            onChange={(e) => change("reviewed", e.target.value)}
          >
            <option value="">Any status</option>
            <option value="false">Pending</option>
            <option value="true">Reviewed</option>
          </select>
        </label>
        <label>
          Sort by
          <select
            value={filters.order}
            onChange={(e) => change("order", e.target.value)}
          >
            <option value="newest">Newest first</option>
            <option value="priority">Priority first</option>
          </select>
        </label>
        <label>
          Event type{" "}
          <select
            value={filters.event_type}
            onChange={(e) => change("event_type", e.target.value)}
          >
            <option value="">All types</option>
            {categories.map((type) => (
              <option key={type} value={type}>
                {type.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        {(["start", "end"] as const).map((key) => (
          <label key={key}>
            {key === "start" ? "From UTC" : "Through UTC"}
            <input
              type="datetime-local"
              step="3600"
              value={filters[key]}
              onChange={(e) => change(key, e.target.value)}
            />
          </label>
        ))}
        <button
          onClick={() => {
            setOffset(0);
            setPage(undefined);
            setFilters(defaults);
          }}
        >
          Clear filters
        </button>
      </div>
      {filters.order === "priority" && (
        <p>
          Elevated first, then Unknown for missing context, then Routine.
          Priority guides review only.
        </p>
      )}
      {invalid
        ? "Start must precede or equal end."
        : error ||
          (!page
            ? "Loading…"
            : !page.items.length
              ? "No matching hourly groups."
              : page.items.map((group) => (
                  <ReviewRow
                    key={group.hour_utc + group.event_type}
                    group={group}
                    onSaved={(reviewed) => {
                      if (
                        filters.reviewed &&
                        filters.reviewed !== String(reviewed)
                      )
                        refresh((n) => n + 1);
                    }}
                  />
                )))}
      {page && (
        <div className="filters">
          <button
            disabled={!offset}
            onClick={() => {
              setPage(undefined);
              setOffset(offset - 10);
            }}
          >
            Previous
          </button>
          Page {offset / 10 + 1}
          <button
            disabled={!page.more}
            onClick={() => {
              setPage(undefined);
              setOffset(offset + 10);
            }}
          >
            Next
          </button>
        </div>
      )}
    </details>
  );
}
