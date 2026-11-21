"""Determinism check helper.

python scratch_determinism.py hash NAME   -> writes det_NAME.json (sha256 per export file)
python scratch_determinism.py run NAME    -> runs the pipeline, then hashes to det_NAME.json
python scratch_determinism.py cmp A B     -> writes det_cmp.txt
"""
import hashlib, json, subprocess, sys, time
from pathlib import Path

EXP = Path("exports")


def snapshot():
    out = {}
    for p in sorted(EXP.rglob("*")):
        if p.is_file():
            out[p.relative_to(EXP).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


cmd = sys.argv[1]
if cmd in ("hash", "run"):
    name = sys.argv[2]
    rc = None
    if cmd == "run":
        t = time.time()
        with open(f"det_{name}.log", "w") as log:
            rc = subprocess.run([sys.executable, "-m", "src.pipeline"], stdout=log,
                                stderr=subprocess.STDOUT).returncode
        dur = time.time() - t
    s = snapshot()
    Path(f"det_{name}.json").write_text(json.dumps(
        {"time": time.ctime(), "rc": rc, "n_files": len(s), "hashes": s}))
else:
    a = json.loads(Path(f"det_{sys.argv[2]}.json").read_text())
    b = json.loads(Path(f"det_{sys.argv[3]}.json").read_text())
    ha, hb = a["hashes"], b["hashes"]
    diff = [k for k in sorted(set(ha) | set(hb)) if ha.get(k) != hb.get(k)]
    lines = [f"A: {a['time']} rc={a['rc']} files={a['n_files']}",
             f"B: {b['time']} rc={b['rc']} files={b['n_files']}",
             f"shots_regret.json A={ha.get('shots_regret.json')} B={hb.get('shots_regret.json')}",
             f"summary.json      A={ha.get('summary.json')} B={hb.get('summary.json')}",
             f"frames: {sum(k.startswith('frames/') for k in ha)} vs {sum(k.startswith('frames/') for k in hb)}",
             f"differing files: {len(diff)} {diff[:20]}",
             "IDENTICAL" if not diff else "NONDETERMINISTIC"]
    Path("det_cmp.txt").write_text("\n".join(lines) + "\n")
