"""Collect results_*.json -> results.csv, results.txt, fig_glom.png  (no new physics here)."""
import json, csv, io, contextlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from run_study import report, HDR, P

main_groups = ["rr", "rb0", "rb1", "rb2", "rb3", "rb4", "rbalu"]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rows = report("results", main_groups)
    print("\nSENSITIVITIES (T/W2 fixed at 0.9 unless noted; compare within this block only)")
    sens = report("results", ["sens1", "sens2"], base_name="SENS R/R COPV (twr2 0.9)")
    print("\nCOPV HOOP ALLOWABLE SWEEP (T/W2 in {1.0,1.4,2.0}; delta vs R/R at same allowable)")
    for sg in (600, 750, 900):
        rr = report("results", [f"sigma{sg}"], base_name=f"SIG{sg} R/R | COPV")
    be = json.load(open("results_breakeven.json"))
    print("\nBREAK-EVEN: R/R COPV, S2 regulated feed system (regulator+He+bottle) scaled, T/W2=1.3")
    for m, g in be: print(f"  x{m:g}: GLOM {g:.0f} kg")
txt = buf.getvalue(); open("results.txt", "w").write(txt); print(txt)

with open("results.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["case","Rb","n","twr2","S1_prop","S2_prop","S2_m0","S1_dry","S2_dry","GLOM","kick_deg","s2_pitch_rate","dv2_trim","S2_tank","S2_feed_sys","S1_tank","S1_feed_sys"])
    for r in rows + sens:
        if not r.get("ok"): w.writerow([r.get("name"), "FAILED"]); continue
        w.writerow([r["name"], r["rb"], r["n"], r["twr2"], round(r["m1p"]), round(r["m2p"]), round(r["m2_m0"]), round(r["m1_dry"]),
                    round(r["m2_dry"]), round(r["glom"]), round(r["kick"],2), round(r["rate"],2), round(r["sim"]["dv2"]),
                    round(r["s2"]["tank"],1), round(r["s2"]["helium_sys"],1), round(r["s1"]["tank"],1), round(r["s1"]["helium_sys"],1)])

# figure: GLOM by case
sel = [r for r in rows if r.get("ok")]
names = [r["name"].replace(" | ", "\n") for r in sel]; vals = [r["glom"] / 1e3 for r in sel]
cols = ["#888" if r["name"].startswith("R/R") else "#c0504d" for r in sel]
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.bar(range(len(sel)), vals, color=cols)
for i, v in enumerate(vals): ax.text(i, v + 0.15, f"{v:.1f}", ha="center", fontsize=8)
ax.set_xticks(range(len(sel))); ax.set_xticklabels(names, fontsize=7)
ax.set_ylabel("closed GLOM (t)"); ax.set_title("50 kg -> 500x500 km: Stage-2 feed system (grey = regulated, red = blowdown)")
plt.tight_layout(); plt.savefig("fig_glom.png", dpi=140)
