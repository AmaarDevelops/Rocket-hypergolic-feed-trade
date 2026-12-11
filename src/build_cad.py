"""Build 3D CAD (STEP + STL + mesh JSON + PNG previews) from cad_dimensions.json (run in results/).
Schematic layout: tank stack + helium bottles only. Axial gaps and the S1/S2 spacing are visual placeholders, NOT design values."""
import json, math, os
import cadquery as cq
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

OUT = os.environ.get("CAD_OUT", "../cad"); FIG = os.environ.get("FIG_OUT", "../figures")
os.makedirs(OUT, exist_ok=True); os.makedirs(FIG, exist_ok=True)
D = json.load(open("cad_dimensions.json"))
GAP, STAGE_SPACING, X_OFFSET = 0.03, 0.6, 2.4
COL = dict(s1=(0.65, 0.68, 0.72), s2=(0.45, 0.55, 0.75), he=(0.25, 0.7, 0.35), prop=(0.95, 0.55, 0.15), ull=(0.6, 0.85, 0.95))

def half_dome(R):
    h = cq.Solid.makeSphere(R, angleDegrees1=0, angleDegrees2=90)                     # upper hemisphere
    return h.transformGeometry(cq.Matrix([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0.5, 0]]))   # 2:1 ellipsoidal head, b = R/2

def tank(R, L):
    cyl = cq.Solid.makeCylinder(R, L)
    top = half_dome(R).translate(cq.Vector(0, 0, L))
    bot = half_dome(R).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    return cyl.fuse(top).fuse(bot).clean()

def sphere(d): return cq.Solid.makeSphere(d / 2, angleDegrees1=-90, angleDegrees2=90)

def stack(stage, x, z0, colr):
    """Returns list of (name, shape, color) and top z. Tank local origin at cylinder bottom."""
    R = stage["diameter_m"] / 2; b = R / 2; parts = []; z = z0
    for nm, L in (("ox_tank", stage["ox_cyl_len_m"]), ("fuel_tank", stage["fuel_cyl_len_m"])):
        zc = z + b
        parts.append((nm, tank(R, L).translate(cq.Vector(x, 0, zc)), colr)); z = zc + L + b + GAP
    if stage["he_bottle_sphere_dia_m"] > 0:
        d = stage["he_bottle_sphere_dia_m"]
        parts.append(("he_bottle", sphere(d).translate(cq.Vector(x, 0, z + d / 2)), COL["he"])); z += d + GAP
    return parts, z

def fill_height(R, L, v_prop):
    b = R / 2; A = math.pi * R * R
    def V(h):
        if h <= b: u = b - h; return A * (2 * b / 3 - u + u**3 / (3 * b * b))
        if h <= b + L: return A * 2 * b / 3 + A * (h - b)
        t = h - b - L; return A * 2 * b / 3 + A * L + A * (t - t**3 / (3 * b * b))
    lo, hi = 0.0, 2 * b + L
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if V(mid) < v_prop: lo = mid
        else: hi = mid
    return lo - b                                    # level relative to cylinder bottom (z=0)

vehicles = {}
for i, (key, v) in enumerate(D.items()):
    x = i * X_OFFSET
    p1, ztop = stack(v["S1"], x, 0.0, COL["s1"])
    p2, ztop2 = stack(v["S2"], x, ztop + STAGE_SPACING, COL["s2"])
    vehicles[key] = dict(parts=[("S1_" + n, s, c) for n, s, c in p1] + [("S2_" + n, s, c) for n, s, c in p2], height=ztop2, x=x)

# ---- assemblies + STEP/STL
def color(c, a=1.0): return cq.Color(c[0], c[1], c[2], a)
asm = cq.Assembly(name="side_by_side")
for key, veh in vehicles.items():
    sub = cq.Assembly(name=key)
    for n, s, c in veh["parts"]: sub.add(s, name=n, color=color(c))
    sub.save(f"{OUT}/vehicle_{key}.step")
    cq.exporters.export(cq.Workplane(obj=cq.Compound.makeCompound([s for _, s, _ in veh["parts"]])), f"{OUT}/vehicle_{key}.stl")
    asm.add(sub, name=key)
asm.save(f"{OUT}/vehicles_side_by_side.step")

# ---- Stage-2 cutaway (propellant vs ullage), y<=0 half kept
cut = {}; cparts = []
for i, (key, v) in enumerate(D.items()):
    s2 = v["S2"]; R = s2["diameter_m"] / 2; x = i * 1.6; z = 0.0
    for nm, L, vp in (("ox", s2["ox_cyl_len_m"], s2["ox_prop_vol_m3"]), ("fuel", s2["fuel_cyl_len_m"], s2["fuel_prop_vol_m3"])):
        b = R / 2; T = tank(R, L)
        hf = fill_height(R, L, vp)
        fillbox = cq.Solid.makeBox(4 * R, 4 * R, hf + b + 0.5, cq.Vector(-2 * R, -2 * R, -b - 0.5))
        half = cq.Solid.makeBox(4 * R, R + 0.2, 4 * R + 2 * L, cq.Vector(-2 * R, -R - 0.2, -2 * R - L))  # keeps y<=0 half; cut face looks toward +y
        Th = T.intersect(half); prop = Th.intersect(fillbox); ull = Th.cut(prop)
        mv = cq.Vector(x, 0, z + b)
        cparts += [(f"{key}_S2_{nm}_propellant", prop.translate(mv), COL["prop"]), (f"{key}_S2_{nm}_ullage", ull.translate(mv), COL["ull"])]
        cut.setdefault(key, []).append(dict(tank=nm, fill_level_m=hf, ullage_frac=s2["ullage_frac_of_prop_vol"]))
        z += b + L + b + GAP
casm = cq.Assembly(name="S2_cutaway")
for n, s, c in cparts: casm.add(s, name=n, color=color(c))
casm.save(f"{OUT}/stage2_cutaway.step")
cq.exporters.export(cq.Workplane(obj=cq.Compound.makeCompound([s for _, s, _ in cparts])), f"{OUT}/stage2_cutaway.stl")

# ---- meshes for viewer + previews
def mesh(shape, tol=0.01):
    v, t = shape.tessellate(tol, 0.3)
    return [[round(p.x, 4), round(p.y, 4), round(p.z, 4)] for p in v], [list(map(int, tri)) for tri in t]
scenes = dict(side_by_side=[], cutaway=[])
for key, veh in vehicles.items():
    for n, s, c in veh["parts"]:
        vv, tt = mesh(s); scenes["side_by_side"].append(dict(name=f"{key}:{n}", color=c, v=vv, t=tt))
for n, s, c in cparts:
    vv, tt = mesh(s); scenes["cutaway"].append(dict(name=n, color=c, v=vv, t=tt))
json.dump(scenes, open(f"{OUT}/meshes.json", "w"))

def render(items, path, elev, azim, title, scale_eq=True):
    fig = plt.figure(figsize=(5.5, 10)); ax = fig.add_subplot(111, projection="3d"); ax.set_axis_off()
    light = np.array([0.4, -0.6, 0.7]); light /= np.linalg.norm(light); allp = []
    for it in items:
        V = np.array(it["v"]); T = np.array(it["t"]); tri = V[T]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
        sh = 0.35 + 0.65 * np.abs(n @ light); base = np.array(it["color"])
        ax.add_collection3d(Poly3DCollection(tri, facecolors=np.clip(sh[:, None] * base, 0, 1), linewidths=0)); allp.append(V)
    P = np.vstack(allp); lo, hi = P.min(0), P.max(0); rng = hi - lo; pad = 0.03 * rng.max()
    ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad); ax.set_zlim(lo[2] - pad, hi[2] + pad)
    ax.set_box_aspect((rng[0] + 2 * pad, rng[1] + 2 * pad, rng[2] + 2 * pad), zoom=1.0)
    ax.view_init(elev, azim); ax.set_title(title, fontsize=9); plt.subplots_adjust(0, 0, 1, 0.95); plt.savefig(path, dpi=130); plt.close()
sb = scenes["side_by_side"]
render(sb, f"{FIG}/cad_side_by_side.png", 8, -70, "Tank stack + He bottles (schematic): R/R COPV (left, 11.6 t) vs R/B n=1.30 (right, 13.1 t)")
render(scenes["cutaway"], f"{FIG}/cad_stage2_cutaway.png", 4, 90, "Stage-2 cutaway: orange = propellant, blue = ullage gas (left: R/B n=1.30, right: R/R)")
print("built:", sorted(os.listdir(OUT))); print({k: [round(x["fill_level_m"], 3) for x in v] for k, v in cut.items()})
print({k: round(v["height"], 2) for k, v in vehicles.items()})
