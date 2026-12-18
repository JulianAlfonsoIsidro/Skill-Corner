import CourtReplay from "./CourtReplay";
import DistributionView from "./DistributionView";
import Filters from "./Filters";
import ShotInspector from "./ShotInspector";
import { useStore } from "./store";

function EmptyState({ detail }: { detail?: string }) {
  return (
    <div className="empty-state" role="alert">
      <span className="eyebrow">SKILL CORNER · ANALYTICS</span>
      <h2>No exported data found</h2>
      <p>
        The app reads <code>exports/shots_regret.json</code> and <code>exports/summary.json</code>.
        Run the analysis pipeline first, then reload:
      </p>
      <pre>python -m src.pipeline</pre>
      {detail && <p style={{ color: "#a00" }}>{detail}</p>}
    </div>
  );
}

export default function App() {
  const { status, error, shots, filteredShots, summary, filters } = useStore();

  if (status === "loading") {
    return (
      <main className="loading-state">
        <span className="eyebrow">SKILL CORNER · ANALYTICS</span>
        <p>Loading shot data…</p>
      </main>
    );
  }
  if (status === "missing") return <EmptyState />;
  if (status === "error") return <EmptyState detail={error ?? undefined} />;

  const meanRegret = shots.length
    ? shots.reduce((total, shot) => total + shot.regret, 0) / shots.length
    : 0;
  const clutch = summary?.clutch[filters.marginBand];
  const clutchDiff = clutch?.diff;
  const clutchDiffCi = clutch?.ci_diff;
  const confidenceIntervalExcludesZero =
    clutchDiffCi?.[0] !== null &&
    clutchDiffCi?.[1] !== null &&
    clutchDiffCi !== undefined &&
    (clutchDiffCi[0] > 0 || clutchDiffCi[1] < 0);

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Clutch Shot Regret home">
          <span className="brand-mark" aria-hidden="true">SC</span>
          <span>SKILL CORNER <span className="brand-divider">/</span> LAB</span>
        </a>
        <span className="topbar-meta">ACB · 2025—26 DATASET</span>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow"><span className="status-dot" /> COUNTERFACTUAL SHOT ANALYSIS</span>
          <h1>Clutch Shot<br /><span>Regret.</span></h1>
          <p>
            Was there a better look on the floor? Explore shot quality and reachable passing options.
            Across every tested margin band, the data found no statistically detectable clutch difference.
          </p>
          <div className="hero-footnote">
            <span>01 — 10 GAMES</span>
            <span>02 — POSITION-BASED MODEL</span>
            <span>03 — GROUP-LEVEL COMPARISON</span>
          </div>
        </div>
        <div className="hero-graphic" aria-hidden="true">
          <div className="court-mark court-mark-outer" />
          <div className="court-mark court-mark-inner" />
          <div className="court-mark court-mark-key" />
          <span className="court-dot court-dot-one" />
          <span className="court-dot court-dot-two" />
          <span className="court-dot court-dot-three" />
          <span className="court-ball">●</span>
          <span className="hero-graphic-label">READ THE FLOOR</span>
        </div>
      </section>

      <section className="metric-grid" aria-label="Dataset summary">
        <article className="metric-card">
          <span className="metric-label">SHOTS ANALYZED</span>
          <strong>{shots.length.toLocaleString()}</strong>
          <span className="metric-note">Across 10 tracked games</span>
        </article>
        <article className="metric-card">
          <span className="metric-label">MEAN REGRET</span>
          <strong>{meanRegret.toFixed(2)}<small> pts</small></strong>
          <span className="metric-note">Across all exported shots</span>
        </article>
        <article className="metric-card metric-card-accent">
          <span className="metric-label">CLUTCH DIFFERENCE <span className="metric-context">≤ {filters.marginBand}</span></span>
          <strong className={clutchDiff !== null && clutchDiff !== undefined && clutchDiff >= 0 ? "value-warm" : "value-cool"}>
            {clutchDiff === null || clutchDiff === undefined
              ? "—"
              : `${clutchDiff > 0 ? "+" : ""}${clutchDiff.toFixed(2)}`}
            <small> pts</small>
          </strong>
          <span className="metric-note">
            {confidenceIntervalExcludesZero ? "95% CI excludes zero" : "95% CI includes zero"}
          </span>
        </article>
        <article className="metric-card">
          <span className="metric-label">MODEL FIT <span className="metric-context">R²</span></span>
          <strong>{summary?.model.r2.toFixed(2) ?? "—"}</strong>
          <span className="metric-note">Position-only · 5-fold by game</span>
        </article>
      </section>

      {summary?.model.low_confidence?.low_confidence && (
        <aside className="confidence-note" role="note">
          <span className="confidence-icon" aria-hidden="true">!</span>
          <span>
            <strong>Interpret with care.</strong> Individual regret estimates are noisy; this
            dashboard is designed for group-level comparisons, not player judgments.
            {summary.model.uncertainty && (
              <> Prediction-range coverage is measured on held-out shooter shots, not hypothetical
                teammate positions. Regret probabilities use an independence approximation and
                are not calibrated decision guarantees.</>
            )}
          </span>
        </aside>
      )}

      <Filters />

      <div className="section-heading">
        <div>
          <span className="eyebrow">THE BIG PICTURE</span>
          <h2>Pressure &amp; decision quality</h2>
        </div>
        <span className="result-count">{filteredShots.length.toLocaleString()} shots in current list</span>
      </div>
      <div className="analysis-grid">
        <DistributionView />
        <CourtReplay />
      </div>

      <ShotInspector />

      <footer className="app-footer">
        <span>CLUTCH SHOT REGRET <span className="brand-divider">/</span> SKILL CORNER</span>
        <span>Exploratory analysis · Not an evaluation of individual players</span>
      </footer>
    </main>
  );
}
