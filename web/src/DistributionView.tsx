import { useMemo } from "react";
import { useStore } from "./store";
import type { CI, NullableNumber, ShotRow } from "./types";

/** Clutch groups smaller than this get a small-sample warning (R10). */
export const SMALL_CLUTCH_SAMPLE = 50;

const BINS = 20;
const W = 360;
const H = 180;
const M = { l: 36, r: 10, t: 10, b: 28 };

interface Hist {
  counts: number[];
  max: number;
}

function histogram(values: number[], lo: number, hi: number): Hist {
  const counts = new Array<number>(BINS).fill(0);
  const span = hi - lo || 1;
  for (const v of values) {
    const i = Math.min(BINS - 1, Math.max(0, Math.floor(((v - lo) / span) * BINS)));
    counts[i] += 1;
  }
  return { counts, max: Math.max(1, ...counts) };
}

function fmt(v: NullableNumber | undefined): string {
  return v === null || v === undefined ? "n/a" : v.toFixed(3);
}

interface PanelProps {
  title: string;
  color: string;
  values: number[];
  lo: number;
  hi: number;
  mean: NullableNumber;
  ci: CI | null;
}

function Panel({ title, color, values, lo, hi, mean, ci }: PanelProps) {
  const hist = histogram(values, lo, hi);
  const iw = W - M.l - M.r;
  const ih = H - M.t - M.b;
  const x = (v: number) => M.l + ((v - lo) / (hi - lo || 1)) * iw;
  const bw = iw / BINS;
  const hasCi = ci !== null && ci[0] !== null && ci[1] !== null;
  return (
    <figure style={{ margin: 0 }}>
      <figcaption>
        <strong>{title}</strong> · n = {values.length}
      </figcaption>
      <svg width={W} height={H} role="img" aria-label={`Regret distribution, ${title}`}>
        {hasCi && (
          <rect
            data-testid="ci-band"
            x={x(ci![0]!)}
            y={M.t}
            width={Math.max(1, x(ci![1]!) - x(ci![0]!))}
            height={ih}
            fill={color}
            opacity={0.25}
          />
        )}
        {hist.counts.map((c, i) => {
          const h = (c / hist.max) * ih;
          return (
            <rect key={i} x={M.l + i * bw + 1} y={M.t + ih - h} width={bw - 2} height={h} fill={color} opacity={0.8} />
          );
        })}
        {mean !== null && hasCi && (
          <line x1={x(mean)} x2={x(mean)} y1={M.t} y2={M.t + ih} stroke="#111" strokeDasharray="4 3" />
        )}
        <line x1={M.l} x2={M.l + iw} y1={M.t + ih} y2={M.t + ih} stroke="#666" />
        <line x1={M.l} x2={M.l} y1={M.t} y2={M.t + ih} stroke="#666" />
        <text x={M.l} y={H - 8} fontSize={10}>{lo.toFixed(2)}</text>
        <text x={M.l + iw} y={H - 8} fontSize={10} textAnchor="end">{hi.toFixed(2)}</text>
        <text x={M.l + iw / 2} y={H - 8} fontSize={10} textAnchor="middle">regret</text>
        <text x={M.l - 4} y={M.t + 8} fontSize={10} textAnchor="end">{hist.max}</text>
        <text x={M.l - 4} y={M.t + ih} fontSize={10} textAnchor="end">0</text>
      </svg>
      <div style={{ fontSize: 12 }}>
        {hasCi ? (
          <>
            Mean {fmt(mean)}, 95% CI [{fmt(ci![0])}, {fmt(ci![1])}]
          </>
        ) : (
          <>Bootstrap CI band not available for this selection.</>
        )}
      </div>
    </figure>
  );
}

/** Regret distribution, clutch vs non-clutch. CI values come from summary.json; nothing is bootstrapped here. */
export default function DistributionView() {
  const { shots, summary, filters } = useStore();

  const gameFiltered = filters.gameId !== null;
  const playerFiltered = filters.playerId !== null;
  const unfiltered = !gameFiltered && !playerFiltered;

  // Per-player clutch aggregates are not shown (R6.5): the player filter is ignored here.
  const { clutch, nonClutch, lo, hi } = useMemo(() => {
    const maxMargin = Number(filters.marginBand);
    const inScope: ShotRow[] = gameFiltered
      ? shots.filter((s) => String(s.game_id) === String(filters.gameId))
      : shots;
    const c: number[] = [];
    const n: number[] = [];
    for (const s of inScope) {
      const isClutch = s.clutch_margin_band !== "none" && s.margin !== null && s.margin <= maxMargin;
      (isClutch ? c : n).push(s.regret);
    }
    const all = [...c, ...n];
    return {
      clutch: c,
      nonClutch: n,
      lo: 0,
      hi: all.length ? Math.max(...all, 1e-6) : 1,
    };
  }, [shots, filters.marginBand, filters.gameId, gameFiltered]);

  const cell = summary?.clutch[filters.marginBand];
  // CI band only when the view matches the population summarised by the pipeline.
  const showBand = !gameFiltered && !!cell;

  return (
    <section aria-label="Regret distribution" style={{ margin: "1rem 0" }}>
      <h2>Regret distribution: clutch vs non-clutch (margin ≤ {filters.marginBand})</h2>
      {clutch.length < SMALL_CLUTCH_SAMPLE && (
        <div role="alert" style={{ color: "#b45309" }}>
          Small sample: the clutch group has only {clutch.length} shot{clutch.length === 1 ? "" : "s"} (&lt; {SMALL_CLUTCH_SAMPLE}).
          Treat differences as exploratory.
        </div>
      )}
      {!showBand && (
        <div role="status" style={{ color: "#555" }}>
          The bootstrap CI band is not available for filtered selections (game filter active).
        </div>
      )}
      {playerFiltered && (
        <div role="status" style={{ color: "#555" }}>
          The player filter does not apply to this view; clutch aggregates are not reported per player.
        </div>
      )}
      <div style={{ display: "flex", flexWrap: "wrap", gap: "1.5rem" }}>
        <Panel
          title="Clutch"
          color="#d9480f"
          values={clutch}
          lo={lo}
          hi={hi}
          mean={showBand ? cell!.mean_clutch : null}
          ci={showBand ? cell!.ci_clutch : null}
        />
        <Panel
          title="Non-clutch"
          color="#1c7ed6"
          values={nonClutch}
          lo={lo}
          hi={hi}
          mean={showBand ? cell!.mean_non_clutch : null}
          ci={showBand ? cell!.ci_non_clutch : null}
        />
      </div>
      {unfiltered && <small>CI band: bootstrap percentile 95% CI computed by the pipeline (summary.json).</small>}
    </section>
  );
}
