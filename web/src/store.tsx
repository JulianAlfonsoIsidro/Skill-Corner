import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { BandKey, Filters, ShotRow, Summary } from "./types";

// Read-only store: loads exports/*.json and filters rows. No analysis logic here.

export type LoadStatus = "loading" | "ready" | "missing" | "error";

const EXPORTS_BASE = `${import.meta.env.BASE_URL}exports`;

export const DEFAULT_FILTERS: Filters = {
  clutchOnly: false,
  marginBand: "5",
  gameId: null,
  playerId: null,
};

/** Plain array filter over exported rows. */
export function filterShots(shots: ShotRow[], f: Filters): ShotRow[] {
  const maxMargin = Number(f.marginBand);
  return shots.filter((s) => {
    if (f.gameId !== null && String(s.game_id) !== String(f.gameId)) return false;
    if (f.playerId !== null && String(s.shooter_id) !== String(f.playerId)) return false;
    if (f.clutchOnly) {
      // clutch-time shots whose exported margin fits the selected band
      if (s.clutch_margin_band === "none" || s.margin === null || s.margin > maxMargin) {
        return false;
      }
    }
    return true;
  });
}

interface Store {
  status: LoadStatus;
  error: string | null;
  shots: ShotRow[];
  summary: Summary | null;
  filters: Filters;
  filteredShots: ShotRow[];
  availableBands: BandKey[];
  setFilters: (patch: Partial<Filters>) => void;
  resetFilters: () => void;
  selectedShotId: string | null;
  selectShot: (id: string | null) => void;
}

const StoreContext = createContext<Store | null>(null);

async function fetchJson<T>(name: string): Promise<T | null> {
  const res = await fetch(`${EXPORTS_BASE}/${name}`, { cache: "no-cache" });
  if (!res.ok) return null;
  // Vite dev server returns index.html (200) for unknown paths; treat as missing.
  const type = res.headers.get("content-type") ?? "";
  if (type.includes("text/html")) return null;
  return (await res.json()) as T;
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<LoadStatus>("loading");
  const [error, setError] = useState<string | null>(null);
  const [shots, setShots] = useState<ShotRow[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [filters, setFiltersState] = useState<Filters>(DEFAULT_FILTERS);
  const [selectedShotId, selectShot] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [s, sum] = await Promise.all([
          fetchJson<ShotRow[]>("shots_regret.json"),
          fetchJson<Summary>("summary.json"),
        ]);
        if (cancelled) return;
        if (!s || !sum) {
          setStatus("missing");
          return;
        }
        setShots(s);
        setSummary(sum);
        setStatus("ready");
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : String(e));
        setStatus("error");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const setFilters = useCallback(
    (patch: Partial<Filters>) => setFiltersState((prev) => ({ ...prev, ...patch })),
    [],
  );
  const resetFilters = useCallback(() => setFiltersState(DEFAULT_FILTERS), []);

  const filteredShots = useMemo(() => filterShots(shots, filters), [shots, filters]);
  const availableBands = useMemo(
    () => (summary ? (Object.keys(summary.clutch) as BandKey[]) : []),
    [summary],
  );

  const value: Store = {
    status,
    error,
    shots,
    summary,
    filters,
    filteredShots,
    availableBands,
    setFilters,
    resetFilters,
    selectedShotId,
    selectShot,
  };
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useStore(): Store {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside StoreProvider");
  return ctx;
}
