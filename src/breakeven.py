"""How much heavier must the S2 regulated feed system (regulator + He + bottle) be for blowdown to win?
Scales P.feed_mult_s2 for R/R | COPV at T/W2 = 1.4 and interpolates against the best blowdown case in results_rb*.json."""
import json
from run_study import design
be = []
for m in (1.0, 1.5, 2.0, 3.0):
    r = design((f"be x{m}", "copv", False, 1.0, dict(feed_mult_s2=m), [1.4])); be.append((m, r["glom"]))
    print(f"R/R COPV, S2 feed system x{m:g}: GLOM {r['glom']:.0f} kg", flush=True)
json.dump(be, open("results_breakeven.json", "w"))
best = min(json.load(open(f"results_rb{i}.json"))[0]["glom"] for i in range(5))
for (m0, g0), (m1, g1) in zip(be, be[1:]):
    if g0 <= best <= g1:
        print(f"best blowdown GLOM {best:.0f} kg -> break-even at feed-system multiplier ~{m0 + (m1-m0)*(best-g0)/(g1-g0):.2f}x"); break
