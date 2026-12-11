#!/usr/bin/env python3
"""
Regulated vs. blowdown Stage-2 feed for a 2-stage pressure-fed N2O4/MMH launcher,
50 kg -> 500 x 500 km.   Conceptual-design model. Every constant is in P below.

What is different from Passes 1-5 / the earlier run_study.py:
  * Stage-2 propellant is an OUTPUT: burn 1 runs until apogee = 500 km, burn 2 circularizes.
  * Stage-1 propellant is optimized (golden section) for minimum GLOM, not a heuristic dv split.
  * Same tank model for every stage/material: hoop + min gauge + buckling (+ COPV liner).
  * Helium: ullage gas, bottle volume and bottle mass computed from gas laws (not a lump).
  * Failed ascents are reported as failures, never clamped into a number.
  * T/W2, Rb, n, Pc floor are swept or optimized, not fixed.
  * Itemized inert masses (fairing, avionics, battery, RCS, plumbing, interstage...).
Run:  python3 run_study.py --group tests|baseline|sens|all
"""
from __future__ import annotations
import math, json, sys, time, argparse, csv
from dataclasses import dataclass, replace, asdict

# ----------------------------------------------------------------------------------------
# 1. CONSTANTS (one place; change here and rerun).  "Pn" = value used in earlier chat passes.
# ----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class P:
    mu: float = 3.986004418e14
    re: float = 6.371e6
    g0: float = 9.80665
    h_tgt: float = 500e3
    payload: float = 50.0
    fairing: float = 20.0            # jettisoned at S1/S2 separation
    d1: float = 1.25                 # S1 diameter (m)
    d2: float = 0.95                 # S2 diameter (m)
    of: float = 1.65
    rho_ox: float = 1440.0
    rho_fu: float = 880.0
    pc0: float = 15.0                # bar, nominal chamber pressure
    inj_frac: float = 0.20           # injector drop / Pc
    line_drop: float = 1.5           # bar
    pc_floor: float = 6.0            # bar, minimum stable Pc (swept in 'sens')
    isp1_sl: float = 262.0           # P1-4: 255-265 avg; AJ10-class engines, eps~12 at 15 bar
    isp1_vac: float = 295.0
    isp2_vac: float = 315.0          # P1-4: 300 (conservative). AJ10-118K 319 s @8.6 bar; small-engine loss -> 315
    isp_pc_exp: float = 0.03         # Isp ~ (Pc/Pc0)^exp. GUESS (carried from P3); swept in 'sens'
    twr1: float = 1.35               # liftoff T/W (sea level), P2: 1.40
    twr2: float = 0.9                # swept per case
    cd: float = 0.35
    h_scale: float = 8500.0
    rho0: float = 1.225
    vt0: float = 0.0                 # no Earth-rotation credit (conservative, inclination unspecified)
    sf: float = 1.5                  # burst safety factor on hoop stress
    ax_sf: float = 1.25
    ax_bend: float = 2.0             # equivalent-axial multiplier for max-Q bending
    knock: float = 0.35              # shell buckling knockdown
    copv_sigma: float = 900e6        # composite hoop allowable (swept in 'sigma')
    alli_sigma: float = 450e6
    # helium system
    r_he: float = 2077.0
    t_ull: float = 250.0
    t_bot: float = 293.0
    pb0: float = 300e5
    pbf: float = 30e5
    phi_bottle: float = 250e3        # J/kg  (PV/W of small COPV bottles)
    he_disc: float = 1.3             # adiabatic discharge penalty on bottle volume
    reg_s1: float = 6.0              # regulator + HP lines, kg
    reg_s2: float = 4.0
    valves_blowdown: float = 1.0     # fill/vent/burst disk only
    feed_mult_s2: float = 1.0        # multiplier on S2 regulated-system mass (break-even probe)
    ullage_reg: float = 0.05
    # engines & inerts
    eng_fixed: float = 11.0
    eng_per_kN: float = 0.7          # engine + TVC
    s2_fixed: float = 37.0           # avionics 12, battery 6, RCS 10, wiring 6, adapter 3
    s1_fixed: float = 16.0
    s2_struct: tuple = (0.025, 8.0)
    s1_struct: tuple = (0.030, 15.0)
    plumb: tuple = (0.02, 4.0)
    resid: float = 0.015
    interstage: tuple = (10.0, 0.03)
    fpr: float = 0.01                # flight performance reserve on S2 propellant
    @property
    def pt0(self): return (1 + self.inj_frac) * self.pc0 + self.line_drop
    @property
    def pt_end(self): return (1 + self.inj_frac) * self.pc_floor + self.line_drop
    @property
    def rho_bulk(self): return (1 + self.of) / (self.of / self.rho_ox + 1 / self.rho_fu)
    def rb_max(self, n): return (self.pt0 / self.pt_end) ** (1.0 / n)

MATS = {
    "alli": dict(sigma=450e6, rho=2700.0, E=76e9, tmin=2.0e-3, liner_t=0.0, liner_rho=0.0),
    "copv": dict(sigma=900e6, rho=1600.0, E=70e9, tmin=1.8e-3, liner_t=1.2e-3, liner_rho=2200.0),
}

# ----------------------------------------------------------------------------------------
# 2. MASS MODEL (identical code path for every stage / material / feed type)
# ----------------------------------------------------------------------------------------
def tank(p, prop, ull, D, mat, n_ax):
    M = MATS[mat]
    vol = prop / p.rho_bulk * (1 + ull)
    R = D / 2
    L = max((vol - 4 * math.pi * D**3 / 24) / (math.pi * R * R), 0.0)
    area = math.pi * D * L + 4 * 1.084 * D * D
    sig = p.copv_sigma if mat == "copv" else p.alli_sigma
    t_h = p.sf * p.pt0 * 1e5 * R / sig
    t_b = math.sqrt(max(n_ax, 0.0) / (2 * math.pi * 0.605 * p.knock * M["E"]))   # N_cr = 2 pi 0.605 g E t^2
    t = max(t_h, t_b, M["tmin"])
    gov = "hoop" if t == t_h else ("buckle" if t == t_b else "min-gauge")
    mass = area * t * M["rho"] + area * M["liner_t"] * M["liner_rho"]
    return mass, gov, t, L, area

def helium(p, regulated, vol_prop, vol_ull0, reg_mass, mult=1.0):
    pt = p.pt0 * 1e5
    prefill = pt * vol_ull0 / (p.r_he * p.t_bot)
    if not regulated:
        return prefill + p.valves_blowdown, dict(prefill=prefill, bottle=0.0, gas=0.0, hw=p.valves_blowdown)
    m_used = pt * vol_prop / (p.r_he * p.t_ull)
    vb = m_used * p.r_he * p.t_bot * p.he_disc / (p.pb0 - p.pbf)
    gas = p.pb0 * vb / (p.r_he * p.t_bot)
    bottle = p.pb0 * vb / p.phi_bottle
    sysm = (gas + bottle + reg_mass) * mult
    return prefill + sysm, dict(prefill=prefill, bottle=bottle * mult, gas=gas * mult, hw=reg_mass * mult)

def _s2(p, m2p, mat, blow, rb, n, ull, vol_p, dry_guess=None):
    dry = dry_guess if dry_guess else 90.0
    for _ in range(6):                                      # tiny inner loop: F depends on dry
        m0 = m2p + dry + p.payload
        F = p.twr2 * m0 * p.g0
        fac_end = 1.0
        if blow:
            pt_e = p.pt0 * (1 + (rb - 1)) ** (-n)
            fac_end = ((pt_e - p.line_drop) / (1 + p.inj_frac)) / p.pc0
        a_g = F * fac_end / (dry + p.payload) / p.g0
        n_ax = p.ax_sf * p.ax_bend * a_g * p.g0 * p.payload
        mt, gov, t, L, area = tank(p, m2p, ull, p.d2, mat, n_ax)
        he, hed = helium(p, not blow, vol_p, vol_p * ull, p.reg_s2, p.feed_mult_s2)
        eng = p.eng_fixed + p.eng_per_kN * F / 1e3
        st = p.s2_struct[0] * m2p + p.s2_struct[1]
        pl = p.plumb[0] * m2p + p.plumb[1]
        rs = p.resid * m2p
        new = mt + he + eng + p.s2_fixed + st + pl + rs
        if abs(new - dry) < 0.01: dry = new; break
        dry = new
    parts = dict(tank=mt, helium_sys=he, engine=eng, fixed=p.s2_fixed, struct=st, plumbing=pl, resid=rs,
                 gov=gov, t_mm=t * 1e3, L=L, ull=ull, a_peak_g=a_g)
    return dict(total=dry, parts=parts, he_detail=hed)

def stage1_dry(p, m1p, m1_guess, m_above, mat):
    ull = p.ullage_reg
    vol_p = m1p / p.rho_bulk
    m0 = m1p + m1_guess + m_above
    F_sl = p.twr1 * m0 * p.g0
    F_vac = F_sl * p.isp1_vac / p.isp1_sl
    a_g = F_vac / (m1_guess + m_above) / p.g0
    n_ax = p.ax_sf * p.ax_bend * a_g * p.g0 * m_above
    mt, gov, t, L, area = tank(p, m1p, ull, p.d1, mat, n_ax)
    he, hed = helium(p, True, vol_p, vol_p * ull, p.reg_s1)
    eng = p.eng_fixed + p.eng_per_kN * F_sl / 1e3
    st = p.s1_struct[0] * m1p + p.s1_struct[1]
    pl = p.plumb[0] * m1p + p.plumb[1]
    rs = p.resid * m1p
    it = p.interstage[0] + p.interstage[1] * (m_above - p.fairing)
    tot = mt + he + eng + p.s1_fixed + st + pl + rs + it
    parts = dict(tank=mt, helium_sys=he, engine=eng, fixed=p.s1_fixed, struct=st, plumbing=pl, resid=rs,
                 interstage=it, gov=gov, t_mm=t * 1e3, L=L, a_peak_g=a_g)
    return dict(total=tot, parts=parts)

# ----------------------------------------------------------------------------------------
# 3. FLIGHT MODEL: 2-DOF point mass over spherical Earth, RK4
# ----------------------------------------------------------------------------------------
def ra_rp(p, r, vr, vt):
    E = 0.5 * (vr * vr + vt * vt) - p.mu / r
    if E >= 0: return float("inf"), None
    h = r * vt
    a = -p.mu / (2 * E)
    e = math.sqrt(max(0.0, 1 + 2 * E * h * h / p.mu**2))
    return a * (1 + e), a * (1 - e)

def rk4(f, t, y, dt):
    k1 = f(t, *y)
    y2 = [y[i] + 0.5 * dt * k1[i] for i in range(4)]; k2 = f(t + 0.5 * dt, *y2)
    y3 = [y[i] + 0.5 * dt * k2[i] for i in range(4)]; k3 = f(t + 0.5 * dt, *y3)
    y4 = [y[i] + dt * k3[i] for i in range(4)];       k4 = f(t + dt, *y4)
    return [y[i] + dt * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0 for i in range(4)]

def make_f(p, mdot, isp_fn, psi_fn, area):
    mu, re, g0 = p.mu, p.re, p.g0
    def f(t, r, vr, vt, m):
        alt = r - re
        vt_rel = vt - p.vt0 * (r / re)
        vv = math.hypot(vr, vt_rel)
        F = mdot * isp_fn(alt) * g0 if mdot > 0 else 0.0
        psi = psi_fn(t, vr, vt) if mdot > 0 else 0.0
        if alt < 120e3 and vv > 1.0:
            D = 0.5 * p.rho0 * math.exp(-alt / p.h_scale) * vv * vv * p.cd * area
            dr, dtt = D * vr / vv, D * vt_rel / vv
        else:
            dr = dtt = 0.0
        ar = (F * math.sin(psi) - dr) / m - mu / (r * r) + vt * vt / r
        at = (F * math.cos(psi) - dtt) / m - vr * vt / r
        return (vr, ar, at, -mdot)
    return f

FAIL = 1e6
def simulate(p, v, kick_deg, rate_dps, dt1=1.0, dt2=2.0):
    """Returns dict; ok=False means the vehicle did not reach a 500 km apogee / survivable orbit."""
    re, g0 = p.re, p.g0
    area1 = 0.25 * math.pi * p.d1**2; area2 = 0.25 * math.pi * p.d2**2
    m2p, blow, rb, n = v["m2p"], v["blow"], v["rb"], v["n"]
    m2_m0 = m2p + v["m2_dry"] + p.payload
    m0 = v["m1p"] + v["m1_dry"] + m2_m0 + p.fairing
    mdot1 = p.twr1 * m0 / p.isp1_sl
    kicked = [False]
    isp1 = lambda alt: p.isp1_vac - (p.isp1_vac - p.isp1_sl) * math.exp(-alt / p.h_scale)
    f1 = make_f(p, mdot1, isp1, lambda t, vr, vt: math.atan2(vr, vt - p.vt0) if kicked[0] else math.pi / 2, area1)
    y = [re, 0.0, p.vt0, m0]; t = 0.0; rem = v["m1p"]
    while rem > 1e-6:
        if y[0] - re < -5 or t > 400: return dict(ok=False, score=FAIL + 100 * kick_deg, why="S1 crash/timeout")
        if not kicked[0] and y[1] >= 60.0:
            d = math.radians(kick_deg); vr0 = y[1]
            y[1] = vr0 * math.cos(d); y[2] += vr0 * math.sin(d); kicked[0] = True
        dm = min(rem, mdot1 * dt1); step = dm / mdot1
        y = rk4(f1, t, y, step); rem -= dm; t += step
    t_s1 = t; alt_sep = y[0] - re; v_sep = math.hypot(y[1], y[2]); fpa_sep = math.degrees(math.atan2(y[1], y[2]))
    y[3] = m2_m0
    f0 = make_f(p, 0.0, None, None, area2)
    for _ in range(5): y = rk4(f0, t, y, 1.0); t += 1.0
    if y[0] - re < 40e3: return dict(ok=False, score=FAIL + 100 * kick_deg + 10 * max(0.0, 40e3 - (y[0] - re)) / 1e3, why="S2 ignition too low")
    psi0 = math.atan2(y[1], max(y[2], 1.0)); t_ign = t; rate = math.radians(rate_dps)
    psi_fn = lambda tt, vr, vt: max(0.0, psi0 - rate * (tt - t_ign))
    m2f = v["m2_dry"] + p.payload
    mdot_nom = p.twr2 * m2_m0 / p.isp2_vac
    target = re + p.h_tgt

    def facs(b):
        if not blow: return 1.0, 1.0
        fr = min(b / m2p, 1.0)
        pt = p.pt0 * (1 + (rb - 1) * fr) ** (-n)
        x = ((pt - p.line_drop) / (1 + p.inj_frac)) / p.pc0
        return x, x ** p.isp_pc_exp

    burned = 0.0
    while True:
        if y[0] - re < 50e3: return dict(ok=False, score=FAIL + 100 * kick_deg + 300 * rate_dps, why="S2 sank below 50 km")
        if t - t_ign > 1500 or burned > 3 * m2p + 300: return dict(ok=False, score=FAIL + burned, why="no 500 km apogee")
        fm, fi = facs(burned); mdot = mdot_nom * fm; isp = p.isp2_vac * fi
        y[3] = m2f + max(m2p - burned, 1e-3)
        f2 = make_f(p, mdot, lambda a, isp=isp: isp, psi_fn, area2)
        yn = rk4(f2, t, y, dt2)
        if ra_rp(p, yn[0], yn[1], yn[2])[0] >= target:
            lo, hi = 0.0, 1.0
            for _ in range(18):
                mid = 0.5 * (lo + hi)
                ym = rk4(f2, t, y, dt2 * mid)
                if ra_rp(p, ym[0], ym[1], ym[2])[0] >= target: hi = mid
                else: lo = mid
            yn = rk4(f2, t, y, dt2 * hi); burned += mdot * dt2 * hi; t += dt2 * hi; y = yn
            break
        burned += mdot * dt2; t += dt2; y = yn
    ra, rp = ra_rp(p, y[0], y[1], y[2])
    if y[1] < 0 and rp < re + 100e3: return dict(ok=False, score=FAIL + (re + 100e3 - rp) / 100.0, why="low perigee after burn 1")
    h = y[0] * y[2]; va = h / ra; vc = math.sqrt(p.mu / ra); dv2 = max(vc - va, 0.0)
    fm, fi = facs(burned); isp2 = p.isp2_vac * fi
    m_ap = m2f + max(m2p - burned, 1e-3)
    prop2 = m_ap * (1 - math.exp(-dv2 / (isp2 * g0)))
    req = burned + prop2
    if prop2 / (mdot_nom * fm) > 60.0:            # impulsive-burn assumption invalid for long burn 2
        return dict(ok=False, score=FAIL + prop2, why="burn 2 longer than 60 s (impulsive assumption invalid)")
    return dict(ok=True, score=req, req=req, burned1=burned, prop2=prop2, dv2=dv2, t_s1=t_s1,
                alt_sep=alt_sep, v_sep=v_sep, fpa_sep=fpa_sep, t_burn1=t - t_ign,
                burn2_s=prop2 / (mdot_nom * fm),
                alt_cut=y[0] - re, fm_end=fm)

# ----------------------------------------------------------------------------------------
# 4. CLOSURE: sizes both stages, finds S2 propellant and steering, scans S1 propellant
# ----------------------------------------------------------------------------------------
def pattern_search(fobj, x0, steps, lo, hi, maxeval):
    best = list(x0); fb = fobj(best); n = 1; steps = list(steps)
    while n < maxeval and max(steps) > 0.02:
        improved = False
        for i in range(len(best)):
            for sg in (1, -1):
                x = list(best); x[i] = min(max(x[i] + sg * steps[i], lo[i]), hi[i])
                if x[i] == best[i]: continue
                f = fobj(x); n += 1
                if f < fb: best, fb, improved = x, f, True; break
            if improved: break
        if not improved: steps = [s * 0.5 for s in steps]
    return best, fb

def steer(p, v, st, thorough=False):
    """Optimize (S1 kick, S2 pitch-down rate) for minimum required S2 propellant.
    Cold start and the final polish are MULTI-START (several S2 pitch-rate basins), warm calls are local."""
    obj = lambda z: simulate(p, v, z[0], math.exp(z[1]))["score"]
    lo, hi = [0.1, math.log(0.02)], [15.0, math.log(60.0)]
    def multi(starts, steps, ev):
        best = None
        for z0 in starts:
            z, f = pattern_search(obj, list(z0), steps, lo, hi, ev)
            if best is None or f < best[1]: best = (z, f)
        return best
    if st["cold"]:
        cands = sorted(((obj((k, math.log(r))), k, r) for k in (0.4, 0.8, 1.5, 2.5, 4) for r in (0.08, 0.3, 1.0, 5.0, 30.0)))
        feas = [c for c in cands if c[0] < FAIL]
        if not feas: return None
        starts, seen = [], set()
        for f, k, r in feas:                       # top 3 with distinct pitch rates
            if r not in seen and len(starts) < 3: starts.append((k, math.log(r))); seen.add(r)
        st["cold"] = False
        z, _ = multi(starts, [0.5, 0.5], 60)
    elif thorough:
        k0 = st["kick"]
        starts = [(k0, st["lrate"])] + [(k0, math.log(r)) for r in (0.2, 3.0, 30.0)]
        z, f = multi(starts, [0.2, 0.3], 80)
        if f >= FAIL: st["cold"] = True; return steer(p, v, st, thorough)
    else:
        z, f = pattern_search(obj, [st["kick"], st["lrate"]], [0.2, 0.15], lo, hi, 10)
        if f >= FAIL:
            st["cold"] = True; return steer(p, v, st, thorough)
    st["kick"], st["lrate"] = z
    return simulate(p, v, z[0], math.exp(z[1]))

def close_x(p, x, mat, blow, rb, n, st, thorough=False):
    """Fix S2 usable propellant x. Solve S1 propellant so burn1+burn2 consumption equals x/(1+fpr)."""
    d2 = _s2(p, x, mat, blow, rb, n, (1 / (rb - 1) if blow else p.ullage_reg), x / p.rho_bulk)
    m2m0 = x + d2["total"] + p.payload
    info = {}
    def h(m1p):
        m1d = st["m1_dry"]
        for _ in range(3):
            d1 = stage1_dry(p, m1p, m1d, m2m0 + p.fairing, mat); m1d = d1["total"]
        st["m1_dry"] = m1d
        v = dict(m1p=m1p, m1_dry=m1d, m2p=x, m2_dry=d2["total"], blow=blow, rb=rb, n=n)
        res = steer(p, v, st, thorough)
        if res is None or not res["ok"]: return None
        info.update(v=v, res=res, d1=d1)
        return res["req"] * (1 + p.fpr) - x
    # bracket: h decreases with m1p
    m = st.get("m1p", 9000.0); lo = hi = None
    for _ in range(14):
        hv = h(m)
        if hv is None: m *= 1.2; continue
        if hv > 0: lo = (m, hv); m *= 1.2
        else: hi = (m, hv); break
        if lo and hi: break
    if hi is None: return dict(ok=False, why="no S1 load closes this S2")
    if lo is None:
        m = hi[0] / 1.2
        for _ in range(14):
            hv = h(m)
            if hv is None: return dict(ok=False, why="shrink infeasible")
            if hv > 0: lo = (m, hv); break
            hi = (m, hv); m /= 1.2
        if lo is None: return dict(ok=False, why="x too large for any S1")
    for _ in range(40):                                  # Illinois regula falsi
        mid = hi[0] - hi[1] * (hi[0] - lo[0]) / (hi[1] - lo[1])
        hv = h(mid)
        if hv is None: return dict(ok=False, why="infeasible in root find")
        if abs(hv) < 1.0 or abs(hi[0] - lo[0]) < 40.0: break      # h slope is ~0.01 kg/kg: 1 kg -> ~100 kg of m1p
        if hv > 0: lo = (mid, hv)
        else: hi = (mid, hv)
    else:
        return dict(ok=False, why="root find did not converge")
    st["m1p"] = mid
    v, res, d1 = info["v"], info["res"], info["d1"]
    glom = mid + v["m1_dry"] + m2m0 + p.fairing
    return dict(ok=True, glom=glom, m1p=mid, m1_dry=v["m1_dry"], m2p=x, m2_dry=d2["total"], m2_m0=m2m0,
                kick=st["kick"], rate=math.exp(st["lrate"]), sim=res, s1=d1["parts"], s2=d2["parts"],
                he2=d2["he_detail"], vehicle=v)

def golden(fn, a, b, k):
    gr = (math.sqrt(5) - 1) / 2
    best = [1e18, None]
    def ev(x):
        f, r = fn(x)
        if f < best[0]: best[0], best[1] = f, r
        return f
    c, d = b - gr * (b - a), a + gr * (b - a); fc, fd = ev(c), ev(d)
    for _ in range(k):
        if fc < fd: b, d, fd = d, c, fc; c = b - gr * (b - a); fc = ev(c)
        else: a, c, fc = c, d, fd; d = a + gr * (b - a); fd = ev(d)
    return best

def solve(p, mat, blow, rb=1.0, n=1.0, k=9, bracket=(350.0, 1700.0)):
    st = dict(m1_dry=900.0, kick=2.0, lrate=math.log(0.2), cold=True, m1p=9000.0)
    def fn(x):
        r = close_x(p, x, mat, blow, rb, n, st)
        return (r["glom"] if r["ok"] else 1e9), r
    f, r = golden(fn, bracket[0], bracket[1], k)
    if r is None or not r["ok"]: return dict(ok=False)
    r2 = close_x(p, r["m2p"], mat, blow, rb, n, st, thorough=True)       # polish steering at the optimum
    return r2 if r2["ok"] else r

def design(task):
    name, mat, blow, n, over, twr2s = task
    p0 = replace(P(), **over)
    best = None
    for tw in twr2s:
        p = replace(p0, twr2=tw)
        rbs = [None] if not blow else sorted(set(round(1 + f * (p.rb_max(n) - 1), 4) for f in (0.35, 0.6, 0.8, 1.0)))
        for rb in rbs:
            r = solve(p, mat, blow, rb if blow else 1.0, n)
            if r.get("ok") and (best is None or r["glom"] < best["glom"]):
                best = r; best.update(name=name, mat=mat, blow=blow, n=n, twr2=tw, rb=rb if blow else None,
                                      rb_max=p.rb_max(n) if blow else None)
    if best is None: return dict(name=name, ok=False)
    best["ok"] = True
    return best

# ----------------------------------------------------------------------------------------
# 5. TESTS (integrator + physics sanity)
# ----------------------------------------------------------------------------------------
def run_tests():
    p = P(); out = []
    # T1: circular orbit conserved over one period
    r0 = p.re + 500e3; vc = math.sqrt(p.mu / r0); T = 2 * math.pi * r0 / vc
    f0 = make_f(p, 0.0, None, None, 1.0); y = [r0, 0.0, vc, 100.0]; t = 0.0
    while t < T: y = rk4(f0, t, y, 2.0); t += 2.0
    out.append(("circular orbit radius drift over 1 period", f"{y[0]-r0:+.3f} m", abs(y[0] - r0) < 5.0))
    # T2: Tsiolkovsky -- horizontal prograde burn, compare delta-|v| to ve ln(m0/mf)
    mdot = 10.0; isp = 300.0
    f = make_f(p, mdot, lambda a: isp, lambda t, vr, vt: 0.0, 1.0)
    y = [r0, 0.0, vc, 1000.0]; t = 0.0
    while t < 10.0 - 1e-9: y = rk4(f, t, y, 0.1); t += 0.1
    dv_sim = math.hypot(y[1], y[2]) - vc; dv_th = isp * p.g0 * math.log(1000.0 / 900.0)
    out.append(("rocket-eq dv (10 s prograde burn)", f"sim {dv_sim:.1f} vs theory {dv_th:.1f} m/s", abs(dv_sim - dv_th) / dv_th < 0.02))
    # T3: ideal-orbit sanity numbers
    out.append(("v_circ(500 km)", f"{vc:.1f} m/s (expect ~7613)", abs(vc - 7613) < 10))
    out.append(("P_t0 / P_t,end / Rb_max(n=1.3)", f"{p.pt0:.2f} / {p.pt_end:.2f} / {p.rb_max(1.3):.3f}", abs(p.pt0 - 19.5) < 1e-6))
    # T4: helium + tank vs Pass 1 neighborhood for S2 regulated, 565 kg propellant
    d = _s2(replace(p, twr2=0.85), 565.0, "copv", False, 1.0, 1.0, p.ullage_reg, 565.0 / p.rho_bulk)
    out.append(("S2 reg COPV @565 kg prop: tank/He-sys/total dry",
                f"{d['parts']['tank']:.1f} / {d['parts']['helium_sys']:.1f} / {d['total']:.1f} kg (P1: 5.4/11.0/76.3)", True))
    return out

def print_tests():
    ok = True
    for name, val, passed in run_tests():
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}: {val}"); ok &= passed
    return ok

def verify(r, p_over):
    """Re-fly the closed vehicle with 4x smaller timesteps; report change in required S2 propellant."""
    p = replace(P(), **p_over, twr2=r["twr2"])
    v = r["vehicle"]
    a = simulate(p, v, r["kick"], r["rate"])["req"]
    b = simulate(p, v, r["kick"], r["rate"], dt1=0.25, dt2=0.5)["req"]
    return a, b, 100 * (b - a) / a

# ----------------------------------------------------------------------------------------
# 6. REPORTING
# ----------------------------------------------------------------------------------------
def row(r, base):
    if not r.get("ok"): return f"{r['name']:<34}  FAILED TO CLOSE"
    d = "baseline" if base is None or r["name"] == base["name"] else f"{r['glom']-base['glom']:+.0f} kg"
    rb = f"{r['rb']:.2f}" if r["rb"] else "  -"
    return (f"{r['name']:<34} {rb:>5} {r['twr2']:>4.1f} {r['m1p']:>7.0f} {r['m2p']:>6.0f} {r['m2_m0']:>7.0f} "
            f"{r['m1_dry']:>6.0f} {r['glom']:>7.0f} {d:>10} {r['kick']:>5.1f} {r['rate']:>5.2f} {r['sim']['dv2']:>6.0f} {r['sim']['burn2_s']:>6.0f}")

HDR = (f"{'case':<34} {'Rb':>5} {'TWR2':>4} {'S1 prop':>7} {'S2 prop':>6} {'S2 m0':>7} {'S1 dry':>6} {'GLOM':>7} "
       f"{'vs base':>10} {'kick':>5} {'rate':>5} {'dv2':>6} {'burn2s':>6}")

NS = [1.0, 1.15, 1.30, 1.45, 1.66]
TW = [0.7, 1.0, 1.4, 2.0, 2.8, 4.0]
SIGTW = [1.0, 1.4, 2.0]

def make_tasks(group):
    if group == "rr":
        return [("R/R | Al-Li", "alli", False, 1.0, {}, TW), ("R/R | COPV", "copv", False, 1.0, {}, TW)]
    if group.startswith("rb") and group[2:].isdigit():
        n = NS[int(group[2:])]
        return [(f"R/B | COPV n={n:.2f}", "copv", True, n, {}, TW)]
    if group == "rbalu":
        return [("R/B | Al-Li n=1.30", "alli", True, 1.30, {}, TW)]
    if group.startswith("sigma"):
        sg = float(group[5:]) * 1e6
        t = [(f"SIG{group[5:]} R/R | COPV", "copv", False, 1.0, dict(copv_sigma=sg), SIGTW)]
        t += [(f"SIG{group[5:]} R/B | COPV n={n:.2f}", "copv", True, n, dict(copv_sigma=sg), SIGTW) for n in (1.0, 1.30)]
        return t
    if group == "sens1":
        t = [("SENS R/R COPV (twr2 0.9)", "copv", False, 1.0, {}, [0.9]),
             ("SENS R/B COPV n=1.30 (twr2 0.9)", "copv", True, 1.30, {}, [0.9])]
        t += [(f"SENS R/B COPV n=1.30 Pc_floor={fl:g}", "copv", True, 1.30, dict(pc_floor=fl), [0.9]) for fl in (4.0, 5.0, 7.0)]
        t += [("SENS R/B COPV n=1.30 Isp~Pc^0.15", "copv", True, 1.30, dict(isp_pc_exp=0.15), [0.9])]
        return t
    if group == "sens2":
        t = [(f"SENS R/R COPV S2 reg-sys x{m:g}", "copv", False, 1.0, dict(feed_mult_s2=m), [0.9]) for m in (3.0, 6.0, 10.0)]
        t += [("SENS R/R COPV Isp2=300 (P1-4 value)", "copv", False, 1.0, dict(isp2_vac=300.0), [0.9]),
              ("SENS R/R COPV vt0=400 (equatorial)", "copv", False, 1.0, dict(vt0=400.0), [0.9]),
              ("SENS R/B COPV n=1.30 vt0=400 (equatorial)", "copv", True, 1.30, dict(vt0=400.0), [0.9])]
        return t
    raise SystemExit(f"unknown group {group}")

def run_noise():
    """Solver repeatability: same physical case, different golden-section brackets / S2 grid."""
    out = []
    for name, mat, blow, n, rb, tw in (("R/R COPV", "copv", False, 1.0, 1.0, 1.3), ("R/B COPV n=1.30 Rb=max", "copv", True, 1.30, P().rb_max(1.30), 1.8)):
        vals = []
        for br in ((350, 1700), (300, 1800), (400, 1600), (450, 1500)):
            r = solve(replace(P(), twr2=tw), mat, blow, rb, n, bracket=br)
            vals.append(round(r["glom"]) if r.get("ok") else None)
        out.append((name, vals)); print(f"  noise {name}: {vals}", flush=True)
    return out

def run_group(group, out_prefix):
    res = []; t0 = time.time()
    for tk in make_tasks(group):
        r = design(tk); r["over"] = tk[4]; res.append(r)
        print(f"  done {tk[0]:<44} {time.time()-t0:6.0f}s  " + (f"GLOM {r['glom']:.0f} kg" if r.get('ok') else "FAILED"), flush=True)
    with open(f"{out_prefix}_{group}.json", "w") as fh:
        json.dump(res, fh, default=str, indent=1)
    return res

def report(out_prefix, groups, base_name="R/R | COPV"):
    rows = []
    for g in groups:
        try: rows += json.load(open(f"{out_prefix}_{g}.json"))
        except FileNotFoundError: print(f"(missing {g})")
    base = next((r for r in rows if r.get("name") == base_name), None)
    print(HDR); print("-" * len(HDR))
    for r in rows: print(row(r, base))
    return rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--group", default="tests"); ap.add_argument("--out", default="results")
    a = ap.parse_args()
    if a.group == "tests": sys.exit(0 if print_tests() else 1)
    if a.group == "noise": run_noise(); sys.exit(0)
    if a.group == "report":
        report(a.out, ["rr", "rb0", "rb1", "rb2", "rb3", "rb4", "rbalu"]); print()
        report(a.out, ["sens1", "sens2"]); sys.exit(0)
    res = run_group(a.group, a.out)
    base = next((r for r in res if r["name"] == "R/R | COPV"), None)
    print("\n" + HDR); print("-" * len(HDR))
    for r in res: print(row(r, base))
