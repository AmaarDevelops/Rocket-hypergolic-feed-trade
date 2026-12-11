"""Time-step convergence: re-optimize steering with 4x smaller steps and compare required S2 propellant."""
import json, math
from run_study import *
rows = {}
for g in ["rr", "rb0"]: rows.update({r["name"]: r for r in json.load(open(f"results_{g}.json"))})
for nm in ("R/R | COPV", "R/B | COPV n=1.00", "R/R | Al-Li"):
    r = rows[nm]; p = replace(P(), **r.get("over", {}), twr2=r["twr2"]); v = r["vehicle"]
    a = simulate(p, v, r["kick"], r["rate"])["req"]
    obj = lambda z: simulate(p, v, z[0], math.exp(z[1]), dt1=0.25, dt2=0.5)["score"]
    z, fb = pattern_search(obj, [r["kick"], math.log(r["rate"])], [0.2, 0.3], [0.1, math.log(0.02)], [15.0, math.log(60.0)], 60)
    print(f"{nm:<20} req S2 prop: dt 1/2 s -> {a:.1f} kg; dt 0.25/0.5 s (steering re-optimized) -> {fb:.1f} kg ({100*(fb-a)/a:+.2f}%)")
