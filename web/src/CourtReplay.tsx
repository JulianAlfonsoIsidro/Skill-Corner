import { useEffect, useState } from "react";
import { useStore } from "./store";
import type { FrameFile, FrameOffense, ShotRow } from "./types";

// Overhead half court at the release frame. Frame coordinates are in feet and
// normalised so the offense attacks negative x, so one half court is drawn as-is.

const EXPORTS_BASE = `${import.meta.env.BASE_URL}exports`;

// Court geometry (feet). Hoop at (-40.75, 0); baseline at x = -47; half court ends at x = 0.
const BASELINE_X = -47;
const HALF_W = 25;
const HOOP_X = -40.75;
const KEY_W = 16; // lane width
const FT_X = BASELINE_X + 19; // free-throw line
const FT_R = 6;
const RESTRICTED_R = 4;
const THREE_R = 23.75;
const CORNER_Y = 22;

// Sequential quality scale (light -> dark). Quality is on a 0-100 scale.
const Q_MIN = 0;
const Q_MAX = 100;
const SCALE: [number, number, number][] = [
  [255, 247, 188],
  [254, 196, 79],
  [236, 112, 20],
  [153, 52, 4],
];

export function qualityColor(q: number): string {
  const t = Math.min(1, Math.max(0, (q - Q_MIN) / (Q_MAX - Q_MIN)));
  const pos = t * (SCALE.length - 1);
  const i = Math.min(SCALE.length - 2, Math.floor(pos));
  const f = pos - i;
  const c = SCALE[i].map((v, k) => Math.round(v + (SCALE[i + 1][k] - v) * f));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

function threePointPath(): string {
  const dx = Math.sqrt(THREE_R ** 2 - CORNER_Y ** 2);
  const cornerEndX = HOOP_X + dx;
  return (
    `M ${BASELINE_X} ${-CORNER_Y} L ${cornerEndX} ${-CORNER_Y} ` +
    `A ${THREE_R} ${THREE_R} 0 0 1 ${cornerEndX} ${CORNER_Y} L ${BASELINE_X} ${CORNER_Y}`
  );
}

function starPoints(cx: number, cy: number, r: number): string {
  const pts: string[] = [];
  for (let k = 0; k < 10; k++) {
    const rad = k % 2 === 0 ? r : r * 0.45;
    const a = -Math.PI / 2 + (k * Math.PI) / 5;
    pts.push(`${(cx + rad * Math.cos(a)).toFixed(2)},${(cy + rad * Math.sin(a)).toFixed(2)}`);
  }
  return pts.join(" ");
}

const line = { stroke: "#555", strokeWidth: 0.2, fill: "none" } as const;

function Court() {
  return (
    <g>
      <rect x={BASELINE_X} y={-HALF_W} width={-BASELINE_X} height={2 * HALF_W} fill="#f4ead5" stroke="#555" strokeWidth={0.3} />
      <rect x={BASELINE_X} y={-KEY_W / 2} width={FT_X - BASELINE_X} height={KEY_W} {...line} />
      <path d={`M ${FT_X} ${-FT_R} A ${FT_R} ${FT_R} 0 0 1 ${FT_X} ${FT_R}`} {...line} />
      <path d={`M ${FT_X} ${-FT_R} A ${FT_R} ${FT_R} 0 0 0 ${FT_X} ${FT_R}`} {...line} strokeDasharray="1 1" />
      <path d={threePointPath()} {...line} />
      <path
        d={`M ${HOOP_X} ${-RESTRICTED_R} A ${RESTRICTED_R} ${RESTRICTED_R} 0 0 1 ${HOOP_X} ${RESTRICTED_R}`}
        {...line}
      />
      <line x1={BASELINE_X + 4} y1={-3} x2={BASELINE_X + 4} y2={3} stroke="#555" strokeWidth={0.3} />
      <circle cx={HOOP_X} cy={0} r={0.75} fill="none" stroke="#d1411e" strokeWidth={0.3} />
    </g>
  );
}

function Legend() {
  const stops = [0, 25, 50, 75, 100];
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, marginTop: 6 }}>
      <span>Shot quality</span>
      <div
        aria-label="Shot quality color scale"
        style={{
          width: 160,
          height: 12,
          border: "1px solid #888",
          background: `linear-gradient(to right, ${stops.map((q) => qualityColor(q)).join(",")})`,
        }}
      />
      <span>{Q_MIN}</span>
      <span style={{ marginLeft: -4 }}>to {Q_MAX}</span>
    </div>
  );
}

function Key() {
  const sw = { display: "inline-block", verticalAlign: "middle", marginRight: 4 } as const;
  return (
    <ul style={{ listStyle: "none", padding: 0, margin: "6px 0 0", fontSize: 12, display: "flex", flexWrap: "wrap", gap: 14 }}>
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" style={sw}>
          <circle r="4" fill="#fdae61" stroke="#000" strokeWidth="1" />
          <circle r="6.5" fill="none" stroke="#1d4ed8" strokeWidth="1.6" />
        </svg>
        Shooter (blue ring)
      </li>
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" style={sw}>
          <polygon points={starPoints(0, 0, 7)} fill="#16a34a" stroke="#064e1f" strokeWidth="0.8" />
        </svg>
        Best alternative (green star, dashed pass)
      </li>
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" style={sw}>
          <circle r="4.5" fill="none" stroke="#666" strokeWidth="1.2" />
        </svg>
        Not pass-reachable (hollow)
      </li>
      <li>
        <svg width="16" height="16" viewBox="-8 -8 16 16" style={sw}>
          <path d="M-4 -4 L4 4 M4 -4 L-4 4" stroke="#334155" strokeWidth="1.6" />
        </svg>
        Defender
      </li>
    </ul>
  );
}

function Replay({ shot, frame }: { shot: ShotRow; frame: FrameFile }) {
  const bestId = String(shot.best_alt_player_id);
  const shooter = frame.offense.find((p) => p.is_shooter);
  const best = frame.offense.find((p) => String(p.player_id) === bestId);
  const bestIsShooter = !!best && !!shooter && best.player_id === shooter.player_id;
  const showAlt = best && !bestIsShooter;

  const R = 1.5;
  const renderPlayer = (p: FrameOffense) => {
    const key = String(p.player_id);
    const hollow = !p.is_shooter && (!p.reachable || p.quality === null);
    const interval = p.quality_interval_90;
    const title = [
      `Player ${key}`,
      p.is_shooter ? "shooter" : p.reachable ? "reachable teammate" : "not pass-reachable",
      p.predicted_quality === null || p.predicted_quality === undefined
        ? "model estimate unavailable"
        : `model estimate ${p.predicted_quality.toFixed(1)}`,
      interval ? `90% prediction interval ${interval[0].toFixed(1)}–${interval[1].toFixed(1)}` : "",
      p.quality_interval_95
        ? `95% prediction interval ${p.quality_interval_95[0].toFixed(1)}–${p.quality_interval_95[1].toFixed(1)}`
        : "",
      p.probability_beats_taken === null || p.probability_beats_taken === undefined
        ? ""
        : `${(p.probability_beats_taken * 100).toFixed(0)}% chance estimate beats taken quality`,
      p.probability_best_available === null || p.probability_best_available === undefined
        ? ""
        : `${(p.probability_best_available * 100).toFixed(0)}% chance best available`,
    ].filter(Boolean).join(" · ");
    return (
      <g key={key}>
        <title>{title}</title>
        {hollow ? (
          <circle cx={p.x} cy={p.y} r={R} fill="none" stroke="#666" strokeWidth={0.35} />
        ) : (
          <circle
            cx={p.x}
            cy={p.y}
            r={R}
            fill={p.quality === null ? "#ddd" : qualityColor(p.quality)}
            stroke="#000"
            strokeWidth={0.25}
          />
        )}
        {p.is_shooter && <circle cx={p.x} cy={p.y} r={R + 0.9} fill="none" stroke="#1d4ed8" strokeWidth={0.45} />}
        {!hollow && p.quality !== null && (
          <text x={p.x} y={p.y + 0.55} fontSize={1.5} textAnchor="middle" fill={p.quality > 60 ? "#fff" : "#000"}>
            {Math.round(p.quality)}
          </text>
        )}
      </g>
    );
  };

  return (
    <div>
      <div className="replay-regret-summary">
        <div className={shot.regret > 0 ? "replay-regret-value has-regret" : "replay-regret-value"} aria-label="Regret">
          Regret {shot.regret.toFixed(1)}
        </div>
        <div className="replay-regret-detail">
          taken {shot.taken_quality.toFixed(1)} → best available {shot.best_available_quality.toFixed(1)}
          {" · "}
          {shot.outcome ? "made" : "missed"}
          {bestIsShooter || !showAlt ? " · shooter was the best option" : ""}
        </div>
      </div>
      {shot.regret_interval_90 && (
        <div className="replay-uncertainty-summary">
          <span>
            90% regret prediction interval: <strong>
              {shot.regret_interval_90[0].toFixed(1)}–{shot.regret_interval_90[1].toFixed(1)}
            </strong>
          </span>
          {shot.regret_interval_95 && (
            <span>
              95% interval: <strong>
                {shot.regret_interval_95[0].toFixed(1)}–{shot.regret_interval_95[1].toFixed(1)}
              </strong>
            </span>
          )}
          {shot.probability_positive_regret !== undefined && (
            <span>
              P(regret &gt; 0): <strong>{(shot.probability_positive_regret * 100).toFixed(0)}%</strong>
            </span>
          )}
        </div>
      )}
      <svg
        viewBox="-48 -26 49 52"
        role="img"
        aria-label="Half court at release"
        style={{ width: "100%", maxWidth: 640, background: "#fff", display: "block" }}
      >
        <Court />
        {showAlt && shooter && (
          <line
            x1={frame.ball[0]}
            y1={frame.ball[1]}
            x2={best.x}
            y2={best.y}
            stroke="#16a34a"
            strokeWidth={0.4}
            strokeDasharray="1.2 0.9"
          />
        )}
        {frame.defense.map((d) => (
          <g key={String(d.player_id)} stroke="#334155" strokeWidth={0.45}>
            <title>{`Defender ${d.player_id}`}</title>
            <line x1={d.x - 1} y1={d.y - 1} x2={d.x + 1} y2={d.y + 1} />
            <line x1={d.x - 1} y1={d.y + 1} x2={d.x + 1} y2={d.y - 1} />
          </g>
        ))}
        {frame.offense.map(renderPlayer)}
        {showAlt && (
          <polygon points={starPoints(best.x, best.y - R - 1.8, 1.8)} fill="#16a34a" stroke="#064e1f" strokeWidth={0.2}>
            <title>{`Best alternative: player ${best.player_id}`}</title>
          </polygon>
        )}
        <circle cx={frame.ball[0]} cy={frame.ball[1]} r={0.6} fill="#f97316" stroke="#7c2d12" strokeWidth={0.2}>
          <title>Ball</title>
        </circle>
      </svg>
      <div className="replay-player-estimates" aria-label="Player shot-quality estimates">
        <div className="replay-estimate-title">
          <strong>PLAYER ESTIMATES</strong>
          <span>Ranges calibrated on observed shots; teammate coverage unverified</span>
        </div>
        <div className="replay-estimate-heading" aria-hidden="true">
          <span>PLAYER</span>
          <span>ACTUAL / MODEL</span>
          <span>90% RANGE</span>
          <span>P&gt;TAKEN/BEST</span>
        </div>
        {frame.offense.map((p) => (
          <div className="replay-estimate-row" key={`estimate-${String(p.player_id)}`}>
            <span className="estimate-player">
              <span className={p.is_shooter ? "estimate-dot shooter-dot" : "estimate-dot"} />
              {p.is_shooter ? "Shooter" : `Player ${p.player_id}`}
            </span>
            {p.quality === null || p.quality === undefined ? (
              <span className="estimate-unavailable">Not scored</span>
            ) : (
              <>
                <span className="estimate-quality" title={p.is_shooter
                  ? `Actual shotQuality ${p.quality.toFixed(1)}; model prediction ${p.predicted_quality?.toFixed(1) ?? "unavailable"}`
                  : `Model predicted shotQuality ${p.predicted_quality?.toFixed(1) ?? p.quality.toFixed(1)}`}>
                  {p.is_shooter
                    ? `${p.quality.toFixed(1)} / ${p.predicted_quality?.toFixed(1) ?? "n/a"}`
                    : `Model ${p.predicted_quality?.toFixed(1) ?? p.quality.toFixed(1)}`}
                </span>
                <span className="estimate-range">
                  {p.quality_interval_90
                    ? `${p.quality_interval_90[0].toFixed(1)}–${p.quality_interval_90[1].toFixed(1)}`
                    : "Range n/a"}
                </span>
                <span className="estimate-probability" title="Probability of beating the actual shot / probability of being the best available option">
                  {p.probability_beats_taken === null || p.probability_beats_taken === undefined
                    ? "—"
                    : `${(p.probability_beats_taken * 100).toFixed(0)}%`}
                  {" / "}
                  {p.probability_best_available === null || p.probability_best_available === undefined
                    ? "—"
                    : `${(p.probability_best_available * 100).toFixed(0)}%`}
                </span>
              </>
            )}
          </div>
        ))}
      </div>
      <Legend />
      <Key />
    </div>
  );
}

export default function CourtReplay() {
  const { shots, selectedShotId } = useStore();
  const shot = shots.find((s) => s.shot_id === selectedShotId) ?? null;
  const [frame, setFrame] = useState<FrameFile | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "ready" | "missing">("idle");

  useEffect(() => {
    if (!shot) {
      setState("idle");
      setFrame(null);
      return;
    }
    let cancelled = false;
    setState("loading");
    (async () => {
      try {
        const res = await fetch(`${EXPORTS_BASE}/frames/${encodeURIComponent(shot.shot_id)}.json`);
        const type = res.headers.get("content-type") ?? "";
        if (!res.ok || type.includes("text/html")) throw new Error("missing");
        const data = (await res.json()) as FrameFile;
        if (cancelled) return;
        setFrame(data);
        setState("ready");
      } catch {
        if (cancelled) return;
        setFrame(null);
        setState("missing");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [shot?.shot_id]);

  return (
    <section className="content-card replay-card" aria-label="Court replay">
      <div className="card-heading">
        <div>
          <span className="eyebrow">RELEASE-FRAME BREAKDOWN</span>
          <h3>Court replay</h3>
          <p className="card-subtitle">Tracked positions · estimated shot quality</p>
        </div>
        {shot && <span className="replay-game-tag">GAME {shot.game_id}</span>}
      </div>
      {!shot && <p className="replay-placeholder"><span aria-hidden="true">↖</span> Select a shot in the table to inspect the floor at release.</p>}
      {shot && state === "loading" && <p className="replay-placeholder">Loading frame…</p>}
      {shot && state === "missing" && <p role="alert">No frame file found for shot {shot.shot_id}.</p>}
      {shot && state === "ready" && frame && <Replay shot={shot} frame={frame} />}
    </section>
  );
}
