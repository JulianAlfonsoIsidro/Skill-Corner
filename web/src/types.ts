// Types mirroring schemas/*.schema.json. Keep in sync with those files.

export type Id = string | number;
export type MarginBand = "none" | "<=5" | "<=6" | "<=10";

/** One row of exports/shots_regret.json */
export interface ShotRow {
  shot_id: string;
  game_id: Id;
  chance_id: Id;
  period: number;
  game_clock: number;
  shot_clock: number | null;
  shooter_id: Id;
  team_id: Id;
  location: [number, number] | null;
  three: boolean;
  outcome: boolean;
  taken_quality: number;
  best_available_quality: number;
  regret: number;
  best_alt_player_id: Id;
  pass_reachable: boolean;
  margin: number | null;
  is_clutch: boolean;
  clutch_margin_band: MarginBand;
  regret_raw: number;
  predicted_taken_quality: number | null;
  regret_interval_90?: [number, number];
  regret_interval_95?: [number, number];
  probability_positive_regret?: number;
  uncertainty_draws?: number;
}

/** exports/frames/{shot_id}.json */
export interface FrameOffense {
  player_id: Id;
  x: number;
  y: number;
  quality: number | null;
  predicted_quality?: number | null;
  quality_interval_90?: [number, number] | null;
  quality_interval_95?: [number, number] | null;
  probability_beats_taken?: number | null;
  probability_best_available?: number | null;
  is_shooter: boolean;
  reachable: boolean;
}
export interface FrameDefense {
  player_id: Id;
  x: number;
  y: number;
}
export interface FrameFile {
  offense: FrameOffense[];
  defense: FrameDefense[];
  ball: [number, number];
  hoop: [number, number];
}

/** exports/summary.json */
export type NullableNumber = number | null;
export type CI = [NullableNumber, NullableNumber];

export interface ClutchCell {
  n_clutch: number;
  n_non_clutch: number;
  mean_clutch: NullableNumber;
  ci_clutch: CI;
  mean_non_clutch: NullableNumber;
  ci_non_clutch: CI;
  diff: NullableNumber;
  ci_diff: CI;
  perm_p: NullableNumber;
  share_regret_gt0_clutch: NullableNumber;
  share_regret_gt0_non_clutch: NullableNumber;
  share_regret_gt10_clutch: NullableNumber;
  share_regret_gt10_non_clutch: NullableNumber;
}

export type BandKey = "5" | "6" | "10";
export type ClutchTable = Record<BandKey, ClutchCell>;

export interface LaneRadiusSensitivity {
  lane_radius: number;
  n_shots: number;
  mean_regret: NullableNumber;
  share_regret_gt0: NullableNumber;
  clutch: ClutchTable;
}

export interface Summary {
  funnel: { stage: string; n: number }[];
  model: {
    mae: number;
    rmse: number;
    r2: number;
    folds: number;
    low_confidence?: { low_confidence: boolean; reasons?: string[] };
    uncertainty?: {
      method: string;
      calibration_games: number;
      calibration_shots: number;
      calibration_population?: string;
      counterfactual_transferability?: string;
      regret_interval_validation?: string;
      regret_draws: number;
      regret_residual_sampling?: string;
      quality_bounds?: [number, number];
      coverage: Record<string, {
        nominal_coverage: number;
        observed_coverage: number;
        mean_width: number;
      }>;
    };
    [k: string]: unknown;
  };
  clutch: ClutchTable;
  sensitivity: {
    margin_bands: ClutchTable;
    lane_radius: Record<string, LaneRadiusSensitivity>;
  };
  params: {
    lane_radius: number;
    pred_error_max: number;
    max_pass_dist: number;
    seed: number;
    [k: string]: unknown;
  };
}

export interface Filters {
  clutchOnly: boolean;
  /** Margin band key; must be one the data exports (summary.clutch keys). */
  marginBand: BandKey;
  gameId: Id | null;
  playerId: Id | null;
}
