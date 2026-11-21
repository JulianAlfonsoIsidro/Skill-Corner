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
  { key: "regret", label: "Regret" },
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
    <section aria-label="Shot inspector">
      <h2>Shot inspector</h2>
      {rows.length === 0 ? (
        <p>No shots match the current filters.</p>
      ) : (
        <div style={{ maxHeight: 360, overflow: "auto" }}>
          <table style={{ borderCollapse: "collapse", width: "100%" }}>
            <thead>
              <tr>
                {COLUMNS.map((c) => (
                  <th
                    key={c.key}
                    onClick={() => onSort(c.key)}
                    aria-sort={
                      c.key === sortKey ? (desc ? "descending" : "ascending") : "none"
                    }
                    style={{
                      cursor: "pointer",
                      position: "sticky",
                      top: 0,
                      background: "#eee",
                      textAlign: "left",
                      padding: "4px 8px",
                    }}
                  >
                    {c.label}
                    {c.key === sortKey ? (desc ? " ▼" : " ▲") : ""}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr
                  key={s.shot_id}
                  onClick={() => selectShot(s.shot_id)}
                  aria-selected={s.shot_id === selectedShotId}
                  style={{
                    cursor: "pointer",
                    background: s.shot_id === selectedShotId ? "#cde" : undefined,
                  }}
                >
                  <td style={{ padding: "4px 8px" }}>{String(s.game_id)}</td>
                  <td style={{ padding: "4px 8px" }}>{s.period}</td>
                  <td style={{ padding: "4px 8px" }}>{formatClock(s.game_clock)}</td>
                  <td style={{ padding: "4px 8px" }}>{String(s.shooter_id)}</td>
                  <td style={{ padding: "4px 8px" }}>{s.taken_quality.toFixed(3)}</td>
                  <td style={{ padding: "4px 8px" }}>{s.best_available_quality.toFixed(3)}</td>
                  <td style={{ padding: "4px 8px" }}>{s.regret.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
