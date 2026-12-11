"""Ascent-model calibration against Rocket Lab Electron (pump-fed LOX/RP-1).
Published inputs (rocketlab.com, Wikipedia): GLOM 12.5-13 t, S1 311 s / 190 kN liftoff, S2 343 s / 25.8 kN,
S2 propellant ~2,000 kg, fairing 44 kg, payload to 500 km SSO ~200 kg (updated), LEO 300 kg.
ASSUMED (not found in primary sources): S1 dry 900 kg (secondary source), S1 propellant 9,300 kg (set so GLOM ~12.7 t),
S2 dry (swept).  Only the ASCENT/CLOSURE physics of run_study.py is tested here, not the pressure-fed mass model."""
import math
from run_study import *

G0 = 9.80665
def req_for_payload(pay, s2_dry, s1p=9300.0, s1d=900.0, s2p=2000.0, vt0=0.0):
    m2m0 = s2p + s2_dry + pay
    glom = s1p + s1d + m2m0 + 44.0
    p = replace(P(), payload=pay, fairing=44.0, d1=1.2, d2=1.2, isp1_sl=311.0, isp1_vac=325.0, isp2_vac=343.0,
                twr1=190e3 / (glom * G0), twr2=25.8e3 / (m2m0 * G0), vt0=vt0)
    v = dict(m1p=s1p, m1_dry=s1d, m2p=s2p, m2_dry=s2_dry, blow=False, rb=1.0, n=1.0)
    st = dict(kick=2.0, lrate=math.log(0.3), cold=True)
    res = steer(p, v, st)
    return (res, glom, p, st) if res and res["ok"] else (None, glom, p, st)

def max_payload(s2_dry, **kw):
    lo, hi = 0.0, 700.0
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        res, glom, p, st = req_for_payload(mid, s2_dry, **kw)
        if res is not None and res["req"] <= kw.get("s2p", 2000.0): lo = mid
        else: hi = mid
    res, glom, p, st = req_for_payload(lo, s2_dry, **kw)
    return lo, glom, res, p

print("Electron-like vehicle, 500 km circular, my ascent model (no Earth-rotation credit)")
print(f"{'S2 dry':>7} {'payload':>8} {'GLOM':>7}  {'S1 burnout':>26}  {'dv2':>5}  ideal-dv / losses")
for s2d in (200.0, 250.0, 300.0, 350.0):
    pay, glom, res, p = max_payload(s2d)
    # ideal rocket-equation dv with the same masses (vacuum Isp, no losses)
    m0 = 9300 + 900 + 2000 + s2d + pay + 44
    dv1 = 0.5 * (311 + 325) * G0 * math.log(m0 / (m0 - 9300))
    m2 = 2000 + s2d + pay
    dv2 = 343 * G0 * math.log(m2 / (m2 - 2000))
    print(f"{s2d:>7.0f} {pay:>8.0f} {glom:>7.0f}  alt {res['alt_sep']/1e3:>4.0f} km v {res['v_sep']:>5.0f} m/s  {res['dv2']:>5.0f}  {dv1+dv2:>5.0f} m/s / {dv1+dv2-7613:>5.0f} m/s")
print("\nPublished: ~200 kg to 500 km SSO (updated figure), 300 kg to LEO (orbit not specified).")
pay0, *_ = max_payload(250.0, vt0=400.0)
print(f"Same vehicle, S2 dry 250 kg, with 400 m/s Earth-rotation credit (equatorial-ish): {pay0:.0f} kg")
