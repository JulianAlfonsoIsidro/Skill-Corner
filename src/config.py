from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MATCHES = DATA / "matches"
EXPORTS = ROOT / "exports"
MODELS = ROOT / "models"

SEED = 42

# Offensive hoop, feet, origin at center court (offense attacks negative x).
# Hoop x is -40.75 (not the textbook -41.75): a least-squares fit of the hoop position
# to shots.location vs shots.distance (task 4.3, 1345 shots) gives (-40.75, 0.0) with
# zero residual, so the tracking/event coordinate frame puts the hoop 1 ft nearer centre.
HOOP_XY = (-40.75, 0.0)
# Defensive hoop (the one offense does NOT attack) after normalisation.
HOOP_DEF_XY = (40.75, 0.0)

# Attack-direction vote: ignore shooters with |x| below this (mid-court), and
# require the winning side to hold at least this share of votes to be "decisive".
FLIP_MIN_ABS_X = 20.0
FLIP_MIN_VOTE_SHARE = 0.8

# Join validation: tracked shooter xy vs shots.location (feet).
JOIN_TOL_FT = 3.0

# Three-point geometry (feet), FIBA lines as used in ACB: arc radius 6.75 m,
# straight corner segments 0.9 m inside the sideline (|y| >= 21.65 ft).
# Cross-checked against shots.three in task 4.3 (src/validate_features.py): with the hoop
# at x=-40.75, a grid search on shots.location gives 99.7% agreement at arc 22.15 / corner
# 21.6 (21.65 gives 99.5%), so the arc is kept and the corner is set to 21.6.
THREE_ARC_RADIUS_FT = 22.15
THREE_CORNER_Y_FT = 21.6

# A defender is "between" player and hoop if within this lateral distance of
# the player->hoop segment (and projected strictly inside it).
BETWEEN_LANE_FT = 3.0

# Shooter tracking quality gate (R2.4): drop if not detected or predError above this (ft).
PRED_ERROR_MAX = 2.0

# Low-confidence rule (R4.3, src/validation.py): flag regret as low-confidence if
# sqrt(2)*RMSE > LOW_CONF_NOISE_RATIO * typical teammate gap, or R2 < LOW_CONF_MIN_R2.
LOW_CONF_NOISE_RATIO = 1.0
LOW_CONF_MIN_R2 = 0.3

# Pass reachability gate (R5.3): a defender within LANE_RADIUS_FT of the pass segment
# (projection strictly between the endpoints) blocks the pass; passes longer than
# MAX_PASS_DIST_FT (about a full half court) are not considered reachable.
LANE_RADIUS = 3.0
MAX_PASS_DIST = 50.0

MIN_TRACKING_BYTES = 1_000_000  # LFS pointer stubs are ~133 bytes
