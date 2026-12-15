import { useMemo } from "react";
import { filterShots, useStore } from "./store";
import type { BandKey, Id } from "./types";

/** Players with fewer shots than this get a small-sample warning (R11 / R6.5: shot-set filter only). */
export const SMALL_PLAYER_SAMPLE = 10;

export default function Filters() {
  const { shots, filters, setFilters, resetFilters, filteredShots, availableBands } = useStore();

  const bands = useMemo(
    () => [...availableBands].sort((a, b) => Number(a) - Number(b)) as BandKey[],
    [availableBands],
  );
  const bandIndex = Math.max(0, bands.indexOf(filters.marginBand));

  const games = useMemo(() => {
    const ids = new Map<string, Id>();
    for (const s of shots) ids.set(String(s.game_id), s.game_id);
    return [...ids.values()].sort((a, b) => String(a).localeCompare(String(b), undefined, { numeric: true }));
  }, [shots]);

  // Shot count per shooter under the other active filters (game, clutch), ignoring the player filter.
  const playerCounts = useMemo(() => {
    const counts = new Map<string, { id: Id; n: number }>();
    for (const s of filterShots(shots, { ...filters, playerId: null })) {
      const k = String(s.shooter_id);
      const e = counts.get(k);
      if (e) e.n += 1;
      else counts.set(k, { id: s.shooter_id, n: 1 });
    }
    return [...counts.values()].sort((a, b) => b.n - a.n);
  }, [shots, filters]);

  const selectedPlayerN =
    filters.playerId === null
      ? null
      : (playerCounts.find((p) => String(p.id) === String(filters.playerId))?.n ?? 0);
  const matchCount = useMemo(
    () => new Set(filteredShots.map((s) => String(s.game_id))).size,
    [filteredShots],
  );

  return (
    <section className="filter-panel" aria-label="Filters">
      <div className="filter-heading">
        <span className="eyebrow">REFINE THE VIEW</span>
        <button className="reset-button" type="button" onClick={resetFilters}>
          Reset filters <span aria-hidden="true">↺</span>
        </button>
      </div>
      <div className="filter-controls">
      <label className="filter-field filter-toggle">
        <input
          type="checkbox"
          checked={filters.clutchOnly}
          onChange={(e) => setFilters({ clutchOnly: e.target.checked })}
        />{" "}
        <span>Clutch shots only</span>
      </label>

      <label className="filter-field margin-field">
        <span className="filter-label">Clutch margin <strong>≤ {filters.marginBand}</strong></span>
        <input
          type="range"
          min={0}
          max={Math.max(0, bands.length - 1)}
          step={1}
          value={bandIndex}
          disabled={!filters.clutchOnly || bands.length < 2}
          onChange={(e) => setFilters({ marginBand: bands[Number(e.target.value)] })}
          aria-valuetext={`${filters.marginBand} points`}
        />
        <small>{bands.map((band) => `≤${band}`).join(" · ")}</small>
      </label>

      <label className="filter-field">
        <span className="filter-label">Game</span>
        <select
          value={filters.gameId === null ? "" : String(filters.gameId)}
          onChange={(e) => setFilters({ gameId: e.target.value === "" ? null : e.target.value })}
        >
          <option value="">All games</option>
          {games.map((g) => (
            <option key={String(g)} value={String(g)}>
              {String(g)}
            </option>
          ))}
        </select>
      </label>

      <label className="filter-field">
        <span className="filter-label">Shooter</span>
        <select
          value={filters.playerId === null ? "" : String(filters.playerId)}
          onChange={(e) => setFilters({ playerId: e.target.value === "" ? null : e.target.value })}
        >
          <option value="">All players</option>
          {playerCounts.map((p) => (
            <option key={String(p.id)} value={String(p.id)}>
              {String(p.id)} ({p.n} shots)
            </option>
          ))}
        </select>
      </label>

      <div className="filter-count" aria-live="polite">
        <strong>{filteredShots.length.toLocaleString()}</strong>
        <span>shots<br />across {matchCount} game{matchCount === 1 ? "" : "s"}</span>
        {selectedPlayerN !== null && selectedPlayerN < SMALL_PLAYER_SAMPLE && (
          <div className="sample-warning" role="status">
            Small sample: this player has only {selectedPlayerN} shot{selectedPlayerN === 1 ? "" : "s"} (&lt; {SMALL_PLAYER_SAMPLE}).
          </div>
        )}
      </div>
      </div>
    </section>
  );
}
