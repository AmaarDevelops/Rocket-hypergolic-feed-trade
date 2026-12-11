from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = Path(__file__).resolve().parents[1]
CAD_DIR = ROOT / "cad"
FIG_DIR = ROOT / "figures"
DIM_PATH = ROOT / "results" / "cad_dimensions.json"


def _colorize_full(centroids: np.ndarray, s1_top: float) -> np.ndarray:
    z = centroids[:, 2]
    r = np.hypot(centroids[:, 0], centroids[:, 1])
    colors = np.tile(np.array([0.93, 0.95, 0.98, 1.0]), (len(z), 1))

    # Nozzle & aft ring
    colors[z < 0.78] = [0.22, 0.25, 0.30, 1.0]
    colors[(z >= 0.78) & (z < 0.86)] = [0.13, 0.16, 0.21, 1.0]

    # S1 raceways
    s1_mask = (z >= 0.86) & (z < s1_top - 0.04)
    colors[s1_mask & (r > 0.626)] = [0.30, 0.35, 0.42, 1.0]

    # Interstage frustum & separation ring
    z_is = s1_top + 0.85
    colors[(z >= s1_top - 0.04) & (z < z_is + 0.04)] = [0.14, 0.17, 0.22, 1.0]

    # S2 raceway
    s2_mask = z >= z_is + 0.04
    colors[s2_mask & (r > 0.476)] = [0.30, 0.35, 0.42, 1.0]
    return colors


def _colorize_cutaway(centroids: np.ndarray, fuel_top_rr: float, fuel_top_rb: float) -> np.ndarray:
    x = centroids[:, 0]
    y = centroids[:, 1]
    z = centroids[:, 2]
    x_center = np.where(x < 0.0, -0.95, 0.95)
    r_local = np.hypot(x - x_center, y)
    fuel_split = np.where(x < 0.0, fuel_top_rr, fuel_top_rb)

    colors = np.tile(np.array([0.93, 0.95, 0.98, 1.0]), (len(z), 1))
    colors[z < 0.96] = [0.22, 0.25, 0.30, 1.0]
    colors[(z >= 0.96) & (z < 1.04)] = [0.13, 0.16, 0.21, 1.0]

    inside = (r_local < 0.468) & (z > 1.04)
    colors[inside & (z >= fuel_split + 0.10)] = [0.84, 0.22, 0.20, 1.0]  # N2O4 oxidizer
    colors[inside & (z < fuel_split + 0.10)] = [0.16, 0.44, 0.88, 1.0]   # MMH fuel
    colors[inside & (z < 1.32) & (x < 0.0)] = [0.95, 0.62, 0.12, 1.0]    # R/R COPV He sphere
    colors[(z >= 1.04) & (r_local > 0.476)] = [0.30, 0.35, 0.42, 1.0]    # Raceway
    return colors


def _shade_faces(mesh: trimesh.Trimesh, base_rgba: np.ndarray) -> np.ndarray:
    light = np.array([0.55, -0.65, 0.85])
    light /= np.linalg.norm(light)
    intensity = np.clip(mesh.face_normals @ light, 0.0, 1.0) * 0.65 + 0.35
    shaded = base_rgba.copy()
    shaded[:, :3] = np.clip(shaded[:, :3] * intensity[:, None], 0.0, 1.0)
    return shaded


def render_side_by_side(dims: dict) -> None:
    rr = trimesh.load(CAD_DIR / "vehicle_RR_COPV.stl", force="mesh")
    rb = trimesh.load(CAD_DIR / "vehicle_RB_COPV_n1.30.stl", force="mesh")

    rr_s1_top = 0.77 + 0.42 + dims["RR_COPV"]["S1"]["tank_stack_len_m"] + 0.36 + 0.12
    rb_s1_top = 0.77 + 0.42 + dims["RB_COPV_n1.30"]["S1"]["tank_stack_len_m"] + 0.36 + 0.12

    rr_colors = _shade_faces(rr, _colorize_full(rr.triangles_center, rr_s1_top))
    rb_colors = _shade_faces(rb, _colorize_full(rb.triangles_center, rb_s1_top))

    rr.apply_translation([-1.25, 0.0, 0.0])
    rb.apply_translation([1.25, 0.0, 0.0])

    fig = plt.figure(figsize=(8.5, 9.5), dpi=220, facecolor="#0f172a")
    ax = fig.add_subplot(111, projection="3d", facecolor="#0f172a")

    for m, col in [(rr, rr_colors), (rb, rb_colors)]:
        poly = Poly3DCollection(m.triangles, facecolors=col, edgecolors="none", antialiased=False)
        ax.add_collection3d(poly)

    z_max = max(rr.bounds[1, 2], rb.bounds[1, 2])
    ax.set_xlim(-2.6, 2.6)
    ax.set_ylim(-2.6, 2.6)
    ax.set_zlim(0.0, z_max + 0.4)
    ax.set_box_aspect((5.2, 5.2, z_max + 0.4))
    ax.view_init(elev=10, azim=-68)
    ax.set_axis_off()

    ax.text(-1.25, 0.0, -0.75, "R/R | COPV\n11,589 kg GLOM", color="#f8fafc", ha="center", va="top", fontsize=10, fontweight="bold")
    ax.text(1.25, 0.0, -0.75, "R/B | COPV (n=1.30)\n13,126 kg GLOM", color="#93c5fd", ha="center", va="top", fontsize=10, fontweight="bold")
    ax.set_title("Full Launch Vehicle Stack Comparison (50 kg → 500 × 500 km)", color="#f8fafc", fontsize=12, pad=10)

    FIG_DIR.mkdir(parents=True, exist_ok=True)
    out = FIG_DIR / "cad_side_by_side.png"
    plt.tight_layout()
    plt.savefig(out, dpi=220, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("Saved:", out)


def render_cutaway(dims: dict) -> None:
    cut = trimesh.load(CAD_DIR / "stage2_cutaway.stl", force="mesh")
    fuel_top_rr = 1.30 + dims["RR_COPV"]["S2"]["fuel_cyl_len_m"] + 2.0 * dims["RR_COPV"]["S2"]["dome_height_m"]
    fuel_top_rb = 1.30 + dims["RB_COPV_n1.30"]["S2"]["fuel_cyl_len_m"] + 2.0 * dims["RB_COPV_n1.30"]["S2"]["dome_height_m"]

    colors = _shade_faces(cut, _colorize_cutaway(cut.triangles_center, fuel_top_rr, fuel_top_rb))

    fig = plt.figure(figsize=(8.5, 7.5), dpi=220, facecolor="#0f172a")
    ax = fig.add_subplot(111, projection="3d", facecolor="#0f172a")

    poly = Poly3DCollection(cut.triangles, facecolors=colors, edgecolors="none", antialiased=False)
    ax.add_collection3d(poly)

    z_min, z_max = cut.bounds[0, 2], cut.bounds[1, 2]
    ax.set_xlim(-1.9, 1.9)
    ax.set_ylim(-1.9, 1.9)
    ax.set_zlim(z_min, z_max + 0.2)
    ax.set_box_aspect((3.8, 3.8, (z_max - z_min) + 0.2))
    ax.view_init(elev=12, azim=-82)
    ax.set_axis_off()

    ax.text(-0.95, 0.0, z_min - 0.35, "R/R Stage 2\n1.56 m stack + 92.5 L He", color="#f8fafc", ha="center", va="top", fontsize=9.5, fontweight="bold")
    ax.text(0.95, 0.0, z_min - 0.35, "R/B Stage 2 (n=1.30)\n2.58 m stack (116% ullage)", color="#93c5fd", ha="center", va="top", fontsize=9.5, fontweight="bold")
    ax.set_title("Stage-2 Section Cutaway: Regulated vs. Blowdown Ullage Stretch", color="#f8fafc", fontsize=12, pad=10)

    out = FIG_DIR / "cad_stage2_cutaway.png"
    plt.tight_layout()
    plt.savefig(out, dpi=220, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("Saved:", out)


def main() -> None:
    dims = json.loads(DIM_PATH.read_text())
    render_side_by_side(dims)
    render_cutaway(dims)


if __name__ == "__main__":
    main()
