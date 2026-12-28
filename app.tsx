import { EventSummary } from "./EventSummary";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Advisory = {
  id: string;
  title: string;
  status: "Known" | "Unknown";
  product: string;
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
    </aside>
  );
}

function useAdvisories(statusFilter: string) {
  const [page, setPage] = useState<{
    catalog: Catalog;
    advisories: Advisory[];
  }>();
  const [selected, setSelected] = useState<Advisory>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setPage(undefined);
    setSelected(undefined);
    setFailed(false);
    const query = statusFilter === "All" ? "" : "?status=" + statusFilter;
    fetch("/api/inbox" + query, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((data: { catalog: Catalog; advisories: Advisory[] }) => {
        if (request.signal.aborted) return;
        setPage(data);
        setSelected(data.advisories[0]);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    // A slower previous filter must never replace the latest results.
    return () => request.abort();
  }, [statusFilter, attempt]);

  return {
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
        {selected.id} / {selected.product}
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
  const { catalog, advisories, selected, setSelected, failed, retry } =
    useAdvisories(statusFilter);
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
      <p>Ransomware campaign use · Latest 25 matches</p>
      <nav aria-label="Ransomware use">
        {["All", "Known", "Unknown"].map((item) => (
          <button
            key={item}
            aria-pressed={statusFilter === item}
            onClick={() => setStatusFilter(item)}
          >
            {item}
          </button>
        ))}
      </nav>
      <section>
        <div aria-live="polite">
          {failed ? (
            <button onClick={retry}>Couldn’t load alerts · Retry</button>
          ) : !advisories ? (
            "Loading…"
          ) : !advisories.length ? (
            "No matching alerts"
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
                {row.id} · {row.product}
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
