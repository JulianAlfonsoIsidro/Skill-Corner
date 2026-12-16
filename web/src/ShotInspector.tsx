import { useMemo, useState } from "react";
import { useStore } from "./store";
import type { ShotRow } from "./types";

type SortKey =
  | "game_id"
  | "period"
  | "game_clock"
  | "shooter_id"
  | "taken_quality"
  | "best_available_quality"
  | "regret";

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: "game_id", label: "Game" },
  { key: "period", label: "Period" },
  { key: "game_clock", label: "Clock" },
  { key: "shooter_id", label: "Shooter" },
  { key: "taken_quality", label: "Taken quality" },
  { key: "best_available_quality", label: "Best available" },
  { key: "regret", label: "Regret / 90% range" },
];

export function formatClock(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Sort a copy of rows by key; ties broken by shot_id for stable output. */
export function sortShots(rows: ShotRow[], key: SortKey, desc: boolean): ShotRow[] {
  const dir = desc ? -1 : 1;
  return [...rows].sort((a, b) => {
    const av = a[key];
    const bv = b[key];
    let c: number;
    if (typeof av === "number" && typeof bv === "number") c = av - bv;
    else c = String(av).localeCompare(String(bv), undefined, { numeric: true });
    return c !== 0 ? c * dir : a.shot_id.localeCompare(b.shot_id);
  });
}

export default function ShotInspector() {
  const { filteredShots, selectedShotId, selectShot } = useStore();
  const [sortKey, setSortKey] = useState<SortKey>("regret");
  const [desc, setDesc] = useState(true);

  const rows = useMemo(() => sortShots(filteredShots, sortKey, desc), [filteredShots, sortKey, desc]);

  const onSort = (key: SortKey) => {
    if (key === sortKey) setDesc(!desc);
    else {
      setSortKey(key);
      setDesc(true);
    }
  };

  return (
    <section className="shot-panel" aria-label="Shot inspector">
      <div className="section-heading shot-heading">
        <div>
          <span className="eyebrow">SHOT-BY-SHOT</span>
          <h2>Shot inspector</h2>
        </div>
        <span className="result-count">{rows.length.toLocaleString()} results · click a row to inspect</span>
      </div>
      {rows.length === 0 ? (
        <p className="empty-table">No shots match the current filters.</p>
      ) : (
        <div className="table-scroll">
          <table className="shot-table">
            <thead>
              <tr>
                {COLUMNS.map((c) => (
                  <th
                    key={c.key}
                    aria-sort={
                      c.key === sortKey ? (desc ? "descending" : "ascending") : "none"
                    }
                  >
                    <button className="sort-button" type="button" onClick={() => onSort(c.key)}>
                      {c.label}
                      <span aria-hidden="true">
                        {c.key === sortKey ? (desc ? " ↓" : " ↑") : ""}
                      </span>
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr
                  key={s.shot_id}
                  className={s.shot_id === selectedShotId ? "selected-row" : undefined}
                  onClick={() => selectShot(s.shot_id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      selectShot(s.shot_id);
                    }
                  }}
                  tabIndex={0}
                  aria-selected={s.shot_id === selectedShotId}
                >
                  <td className="game-cell">{String(s.game_id)}</td>
                  <td>Q{s.period}</td>
                  <td>{formatClock(s.game_clock)}</td>
                  <td>{String(s.shooter_id)}</td>
                  <td>{s.taken_quality.toFixed(1)}</td>
                  <td>{s.best_available_quality.toFixed(1)}</td>
                  <td
                    className={s.regret > 0 ? "regret-cell" : "zero-regret-cell"}
                    title={s.probability_positive_regret === undefined
                      ? undefined
                      : `Estimated probability regret is positive: ${(s.probability_positive_regret * 100).toFixed(1)}%`}
                  >
                    <span>{s.regret.toFixed(1)}</span>
                    {s.regret_interval_90 && (
                      <small className="regret-interval">
                        [{s.regret_interval_90[0].toFixed(1)}, {s.regret_interval_90[1].toFixed(1)}]
                      </small>
                    )}
                    {s.probability_positive_regret !== undefined && (
                      <small className="regret-probability">
                        P(regret &gt; 0) {(s.probability_positive_regret * 100).toFixed(0)}%
                      </small>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
