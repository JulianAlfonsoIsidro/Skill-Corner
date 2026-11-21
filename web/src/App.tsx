import CourtReplay from "./CourtReplay";
import DistributionView from "./DistributionView";
import Filters from "./Filters";
import ShotInspector from "./ShotInspector";
import { useStore } from "./store";

function EmptyState({ detail }: { detail?: string }) {
  return (
    <div role="alert" style={{ maxWidth: 560, margin: "4rem auto", fontFamily: "sans-serif" }}>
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
  const { status, error, shots, filteredShots, summary } = useStore();

  if (status === "loading") return <p style={{ fontFamily: "sans-serif" }}>Loading…</p>;
  if (status === "missing") return <EmptyState />;
  if (status === "error") return <EmptyState detail={error ?? undefined} />;

  return (
    <main style={{ fontFamily: "sans-serif", padding: "1rem" }}>
      <h1>Clutch Shot Regret</h1>
      <p>
        {filteredShots.length} of {shots.length} shots shown
        {summary ? ` (model R² ${summary.model.r2.toFixed(2)})` : ""}.
      </p>
      <Filters />
      <DistributionView />
      <ShotInspector />
      <CourtReplay />
    </main>
  );
}
