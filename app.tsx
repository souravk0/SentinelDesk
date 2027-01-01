import { CatalogTrends, type Month } from "./CatalogTrends";
import { EventSummary } from "./EventSummary";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Advisory = {
  id: string;
  title: string;
  status: "Known" | "Unknown";
  product: string;
  vendor: string | null;
  observed: string;

  action: string;
};

const refreshLabels = {
  bundled: "Bundled snapshot · No refresh attempted",
  downloaded: "Official download validated",
  imported: "Local file validated · Origin unverified",
  failed: "Refresh failed · Showing last valid snapshot",
};

type Catalog = {
  version: string;
  missing_vendors: number;
  released: string;
  total: number;
  source: string;
  refresh: keyof typeof refreshLabels;
};

function CatalogSummary({
  catalog,
  shown,
}: {
  catalog: Catalog;
  shown: number;
}) {
  return (
    <aside aria-label="Catalog status">
      <a href={catalog.source}>Official CISA KEV feed</a> · {catalog.version}
      <div>
        Released {catalog.released.slice(0, 10)} UTC ·{" "}
        {catalog.total.toLocaleString("en-US")} records · {shown} shown
      </div>
      <strong role="status">{refreshLabels[catalog.refresh]}</strong>
      {catalog.missing_vendors > 0 && (
        <p>
          {catalog.missing_vendors} records lack vendor names. Refresh from CISA
          for full coverage.
        </p>
      )}
    </aside>
  );
}

type DateRange = { start: string; end: string };
const noDates = { start: "", end: "" };

function dateError({ start, end }: DateRange) {
  if ([start, end].some((value) => value && value.length !== 10))
    return "Use four-digit years.";
  return start && end && start > end
    ? "Start date must be on or before end date."
    : "";
}

function CatalogDates({
  dates,
  change,
}: {
  dates: DateRange;
  change: (dates: DateRange) => void;
}) {
  const error = dateError(dates);
  return (
    <fieldset className="catalog-dates">
      <legend>Date added to CISA KEV</legend>
      <p id="date-help">
        Both dates are included. Leave either blank for an open range.
      </p>
      {(["start", "end"] as const).map((key) => (
        <label key={key}>
          {key === "start" ? "Start date" : "End date"}
          <input
            type="date"
            value={dates[key]}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "date-help date-error" : "date-help"}
            onChange={(event) =>
              change({ ...dates, [key]: event.target.value })
            }
          />
        </label>
      ))}
      <button type="button" onClick={() => change(noDates)}>
        Clear dates
      </button>
      {error && (
        <p role="alert" id="date-error">
          {error}
        </p>
      )}
    </fieldset>
  );
}

type InboxResult = {
  matches: number;
  trends: Month[];
  catalog: Catalog;
  advisories: Advisory[];
};

function useAdvisories(
  statusFilter: string,
  term: string,
  number: number,
  dates: DateRange,
) {
  const [page, setPage] = useState<InboxResult>();
  const [selected, setSelected] = useState<Advisory>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setPage(undefined);
    setSelected(undefined);
    setFailed(false);
    if (dateError(dates)) return;
    const params = new URLSearchParams();
    if (dates.start) params.set("start", dates.start);
    if (dates.end) params.set("end", dates.end);
    if (statusFilter !== "All") params.set("status", statusFilter);
    if (term) params.set("q", term);
    if (number > 1) params.set("page", String(number));
    const query = params.size ? "?" + params : "";
    fetch("/api/inbox" + query, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then(
        (data: InboxResult) => {
          if (request.signal.aborted) return;
          setPage(data);
          setSelected(data.advisories[0]);
        },
      )
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    // A slower previous filter must never replace the latest results.
    return () => request.abort();
  }, [statusFilter, term, number, attempt, dates]);

  return {
    trends: page?.trends,
    matches: page?.matches,
    advisories: page?.advisories,
    catalog: page?.catalog,
    selected,
    setSelected,
    failed,
    retry: () => setAttempt((value) => value + 1),
  };
}

function AdvisoryDetails({ selected }: { selected: Advisory }) {
  return (
    <article aria-live="polite">
      <small>
        {selected.id} / {selected.vendor ?? "Vendor unavailable"} ·{" "}
        {selected.product}
      </small>
      <h2>{selected.title}</h2>
      <h3>Ransomware use</h3>
      {selected.status} · Added to catalog {selected.observed}
      <p>
        Unknown means unconfirmed ransomware use. Catalog addition dates are not
        incident dates. Local exposure has not been assessed.
      </p>
      <h3>CISA action</h3>
      {selected.action}
    </article>
  );
}

function Inbox() {
  const [statusFilter, setStatusFilter] = useState("All");
  const [draft, setDraft] = useState("");
  const [term, setTerm] = useState("");
  const [dates, setDates] = useState<DateRange>(noDates);
  const [number, setNumber] = useState(1);
  function search(value: string) {
    setDraft(value);
    setTerm(value.trim());
    setNumber(1);
  }
  const { trends, matches, catalog, advisories, selected, setSelected, failed, retry } =
    useAdvisories(statusFilter, term, number, dates);
  return (
    <main>
      <header>
        <strong>◈ SentinelDesk</strong>
        <small>CISA KEV</small>
      </header>
      <EventSummary />
      <h1>Exploited vulnerabilities</h1>
      {catalog && advisories && (
        <CatalogSummary catalog={catalog} shown={advisories.length} />
      )}
      <form
        role="search"
        className="catalog-search"
        onSubmit={(event) => {
          event.preventDefault();
          search(draft);
          retry();
        }}
      >
        <label htmlFor="catalog-term">Vendor or product</label>
        <input
          id="catalog-term"
          type="search"
          maxLength={100}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Microsoft or Windows"
        />
        <button type="submit">Search</button>
        <button type="button" onClick={() => search("")}>
          Clear search
        </button>
      </form>
      <CatalogDates
        dates={dates}
        change={(value) => {
          setDates(value);
          setNumber(1);
        }}
      />
      <p>Ransomware campaign use</p>
      <nav aria-label="Ransomware use">
        {["All", "Known", "Unknown"].map((item) => (
          <button
            key={item}
            aria-pressed={statusFilter === item}
            onClick={() => {
              setNumber(1);
              setStatusFilter(item);
            }}
          >
            {item}
          </button>
        ))}
      </nav>
      {trends && <CatalogTrends months={trends} />}
      <div className="filters">
        <span role="status">
          {dateError(dates)
            ? "Check date range"
            : matches === undefined
              ? failed
                ? "Search unavailable"
                : "Searching…"
              : matches +
                " matches" +
                (term ? " for “" + term + "”" : "") +
                " · Page " +
                number +
                " of " +
                Math.max(1, Math.ceil(matches / 25))}
        </span>
        <button disabled={number <= 1} onClick={() => setNumber(number - 1)}>
          Previous results
        </button>
        <button
          disabled={matches === undefined || number * 25 >= matches}
          onClick={() => setNumber(number + 1)}
        >
          Next results
        </button>
      </div>
      <section>
        <div aria-live="polite">
          {dateError(dates) ? null : failed ? (
            <button onClick={retry}>Couldn’t load alerts · Retry</button>
          ) : !advisories ? (
            "Loading…"
          ) : !advisories.length ? (
            matches ? (
              <button onClick={() => setNumber(1)}>
                Catalog changed · Return to first page
              </button>
            ) : (
              "No matching alerts. Try a different vendor, product or filter."
            )
          ) : (
            advisories.map((row) => (
              <button
                className="row"
                key={row.id}
                aria-pressed={selected?.id === row.id}
                onClick={() => setSelected(row)}
              >
                <small className={row.status}>{row.status}</small>
                <time>{row.observed}</time>
                <b>{row.title}</b>
                {row.id} · {row.vendor ?? "Vendor unavailable"} · {row.product}
              </button>
            ))
          )}
        </div>
        {selected && <AdvisoryDetails selected={selected} />}
      </section>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<Inbox />);
