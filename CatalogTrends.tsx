import { useState } from "react";

export type Month = {
  month: string;
  start: string;
  end: string;
  known: number;
  unknown: number;
};

export function CatalogTrends({ months }: { months: Month[] }) {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? months : months.slice(0, 6);
  const peak = shown.reduce((n, row) => Math.max(n, row.known + row.unknown), 1);
  const known = months.reduce((n, row) => n + row.known, 0);
  const unknown = months.reduce((n, row) => n + row.unknown, 0);

  return (
    <div className="trends" role="region" aria-labelledby="trend-title">
      <h2 id="trend-title">Monthly KEV additions</h2>
      <p>Dates show when CISA listed a vulnerability. They do not measure attacks.</p>
      {!months.length ? (
        <p>No overlap with this catalog’s date coverage.</p>
      ) : (
        <>
          <p className="trend-total">
            All filtered months · {known.toLocaleString()} known ·{" "}
            {unknown.toLocaleString()} unknown ransomware use
          </p>
          <table id="trend-table">
            <caption>
              {shown.at(-1)?.start} through {shown[0].end} · Ransomware use
            </caption>
            <thead>
              <tr>
                <th scope="col">Month</th>
                <th scope="col">Known</th>
                <th scope="col">Unknown</th>
                <th scope="col">Total</th>
              </tr>
            </thead>
            <tbody>
              {shown.map(({ month, known, unknown }) => (
                <tr key={month}>
                  <th scope="row">{month}</th>
                  <td>{known}</td>
                  <td>{unknown}</td>
                  <td>
                    {known + unknown}
                    <span aria-hidden="true" className="trend-bar">
                      <i style={{width: (100 * known) / peak + "%"}} />
                      <i style={{width: (100 * unknown) / peak + "%"}} />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>Unknown means unconfirmed. Zero means no matching additions in the displayed interval.</p>
          {months.length > 6 && (
            <button aria-controls="trend-table" aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}>
              {expanded ? "Show latest six months" : "Show all months"}
            </button>
          )}
        </>
      )}
    </div>
  );
}
