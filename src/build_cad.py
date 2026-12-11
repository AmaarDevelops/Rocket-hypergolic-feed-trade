from __future__ import annotations

import json
import math
from pathlib import Path
import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
DIM_PATH = ROOT / "results" / "cad_dimensions.json"
CAD_DIR = ROOT / "cad"


def rao_bell_nozzle(
    r_throat: float,
    area_ratio: float,
    bell_fraction: float = 0.80,
    wall_t: float = 0.008,
    n_pts: int = 24,
) -> cq.Workplane:
    """Revolve a Thrust-Optimized Parabolic (Rao) bell nozzle + chamber stub."""
    eps = max(area_ratio, 4.0)
    r_exit = r_throat * math.sqrt(eps)
    r_chamber = 1.65 * r_throat
    l_chamber = 2.2 * r_throat

    theta_n = math.radians(26.0 + 3.0 * math.log10(eps))
    theta_e = math.radians(max(7.0, 14.5 - 3.2 * math.log10(eps)))
    l_bell = bell_fraction * ((math.sqrt(eps) - 1.0) * r_throat) / math.tan(math.radians(15.0))

    nx = 0.382 * r_throat * math.sin(theta_n)
    ny = r_throat + 0.382 * r_throat * (1.0 - math.cos(theta_n))
    ex = l_bell
    ey = r_exit

    m1 = math.tan(theta_n)
    m2 = math.tan(theta_e)
    qx = (ey - ny - m2 * ex + m1 * nx) / max(m1 - m2, 1e-4)
    qy = ny + m1 * (qx - nx)

    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []

    z_ch_top = l_chamber + 1.5 * r_throat
    outer_pts.append((r_chamber + wall_t, z_ch_top))
    outer_pts.append((r_chamber + wall_t, 1.5 * r_throat))
    outer_pts.append((r_throat + wall_t, 0.0))

    for i in range(1, n_pts + 1):
        t = i / n_pts
        bx = (1.0 - t) ** 2 * nx + 2.0 * (1.0 - t) * t * qx + t**2 * ex
        by = (1.0 - t) ** 2 * ny + 2.0 * (1.0 - t) * t * qy + t**2 * ey
        outer_pts.append((by + wall_t, -bx))

    for r_o, z_o in reversed(outer_pts[3:]):
        inner_pts.append((max(r_o - wall_t, 0.005), z_o))
    inner_pts.append((r_throat, 0.0))
    inner_pts.append((r_chamber, 1.5 * r_throat))
    inner_pts.append((r_chamber, z_ch_top))

    profile = outer_pts + inner_pts
    wp = cq.Workplane("XZ").polyline(profile).close()
    return wp.revolve(360.0, (0, 0, 0), (0, 1, 0))


def ellipsoidal_tank(
    radius: float,
    cyl_len: float,
    dome_h: float,
    z_bottom_dome_tip: float,
    wall_t: float | None = None,
) -> cq.Workplane:
    """Create a cylinder capped with 2:1 ellipsoidal domes."""
    z_cyl_bot = z_bottom_dome_tip + dome_h
    z_cyl_top = z_cyl_bot + cyl_len

    pts: list[tuple[float, float]] = []
    n_arc = 16
    for i in range(n_arc + 1):
        ang = -0.5 * math.pi + (0.5 * math.pi) * (i / n_arc)
        r = radius * math.cos(ang)
        z = z_cyl_bot + dome_h * math.sin(ang)
        pts.append((max(r, 0.0), z))

    for i in range(n_arc + 1):
        ang = (0.5 * math.pi) * (i / n_arc)
        r = radius * math.cos(ang)
        z = z_cyl_top + dome_h * math.sin(ang)
        pts.append((max(r, 0.0), z))

    if wall_t is None:
        return cq.Workplane("XZ").polyline(pts).close().revolve(360.0, (0, 0, 0), (0, 1, 0))

    inner: list[tuple[float, float]] = []
    for r, z in reversed(pts):
        r_in = max(r - wall_t, 0.0)
        z_in = z + wall_t if z < z_cyl_bot else (z - wall_t if z > z_cyl_top else z)
        inner.append((r_in, z_in))
    return cq.Workplane("XZ").polyline(pts + inner).close().revolve(360.0, (0, 0, 0), (0, 1, 0))


def separation_ring(
    radius: float,
    z_center: float,
    height: float = 0.09,
    flange_out: float = 0.022,
) -> cq.Workplane:
    """Bolted/clamped stage separation ring with upper and lower flanges."""
    r_in = radius - 0.012
    r_body = radius + 0.006
    r_flange = radius + flange_out
    h2 = 0.5 * height
    hf = 0.016
    prof = [
        (r_in, z_center - h2),
        (r_flange, z_center - h2),
        (r_flange, z_center - h2 + hf),
        (r_body, z_center - h2 + hf),
        (r_body, z_center + h2 - hf),
        (r_flange, z_center + h2 - hf),
        (r_flange, z_center + h2),
        (r_in, z_center + h2),
    ]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360.0, (0, 0, 0), (0, 1, 0))


def outer_skin_cylinder(
    radius: float,
    z_bot: float,
    z_top: float,
    skin_t: float = 0.006,
    cutaway: bool = False,
) -> cq.Workplane:
    """Cylindrical airframe skin, optionally half-sectioned for cutaway views."""
    prof = [
        (radius - skin_t, z_bot),
        (radius, z_bot),
        (radius, z_top),
        (radius - skin_t, z_top),
    ]
    ang = 180.0 if cutaway else 360.0
    return cq.Workplane("XZ").polyline(prof).close().revolve(ang, (0, 0, 0), (0, 1, 0))


def avionics_raceway(
    radius: float,
    z_bot: float,
    z_top: float,
    width: float = 0.075,
    depth: float = 0.036,
    angle_deg: float = 0.0,
) -> cq.Workplane:
    """Chamfered external cable/propellant tunnel running along the airframe."""
    length = z_top - z_bot
    if length <= 0.05:
        return cq.Workplane("XY")
    cham = 0.012
    prof = [
        (-0.5 * width, 0.0),
        (0.5 * width, 0.0),
        (0.5 * width - cham, depth),
        (-0.5 * width + cham, depth),
    ]
    duct = (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .polyline(prof)
        .close()
        .extrude(length)
        .translate((0.0, radius - 0.003, 0.0))
    )
    if angle_deg != 0.0:
        duct = duct.rotate((0, 0, 0), (0, 0, 1), angle_deg)
    return duct


def ogive_fairing(
    r_base: float,
    z_base: float,
    cyl_len: float = 0.55,
    nose_len: float = 1.35,
    wall_t: float = 0.008,
    cutaway: bool = False,
) -> cq.Workplane:
    """Tangent-ogive payload fairing with cylindrical shoulder and blunt nose cap."""
    rho = (r_base**2 + nose_len**2) / (2.0 * r_base)
    r_tip = 0.035
    pts: list[tuple[float, float]] = [(r_base, z_base), (r_base, z_base + cyl_len)]
    n_pts = 24
    for i in range(1, n_pts + 1):
        frac = i / n_pts
        x = frac * nose_len
        y = math.sqrt(max(rho**2 - (nose_len - x) ** 2, 0.0)) + r_base - rho
        pts.append((max(y, r_tip), z_base + cyl_len + x))
    pts.append((0.0, z_base + cyl_len + nose_len + 0.015))

    inner: list[tuple[float, float]] = []
    for r, z in reversed(pts):
        inner.append((max(r - wall_t, 0.0), z - (wall_t if r == 0.0 else 0.0)))

    ang = 180.0 if cutaway else 360.0
    return cq.Workplane("XZ").polyline(pts + inner).close().revolve(ang, (0, 0, 0), (0, 1, 0))


def clustered_copv_spheres(
    total_vol_l: float,
    stage_radius: float,
    z_center: float,
    n_bottles: int = 4,
) -> list[cq.Workplane]:
    """Package total helium volume into n_bottles spheres that fit inside the stage."""
    if total_vol_l <= 0.1:
        return []
    v_each_m3 = (total_vol_l / 1000.0) / n_bottles
    r_bottle = ((3.0 * v_each_m3) / (4.0 * math.pi)) ** (1.0 / 3.0)
    r_orbit = min(stage_radius - r_bottle - 0.025, 0.52 * stage_radius)
    bottles: list[cq.Workplane] = []
    for k in range(n_bottles):
        theta = (2.0 * math.pi * k) / n_bottles + 0.25 * math.pi
        bx = r_orbit * math.cos(theta)
        by = r_orbit * math.sin(theta)
        sph = cq.Workplane("XY").workplane(offset=z_center).center(bx, by).sphere(r_bottle)
        bottles.append(sph)
    return bottles


def build_vehicle(spec: dict, x_offset: float = 0.0, cutaway_s2_only: bool = False) -> cq.Assembly:
    """Assemble full rocket (or Stage-2 cutaway) from cad_dimensions.json entry."""
    assy = cq.Assembly(name=spec["name"].replace(" ", "_").replace("|", ""))
    s1 = spec["S1"]
    s2 = spec["S2"]

    r1 = 0.5 * s1["diameter_m"]
    r2 = 0.5 * s2["diameter_m"]

    nozzle1_len = 0.95
    thrust_skirt1 = 0.42
    intertank1 = 0.36
    interstage_len = 0.85
    thrust_skirt2 = 0.30
    intertank2 = 0.22

    # Stage 1 Rao bell nozzle
    nozzle1 = rao_bell_nozzle(r_throat=0.115, area_ratio=16.0, bell_fraction=0.80, wall_t=0.010)
    assy.add(
        nozzle1.translate((x_offset, 0.0, nozzle1_len)),
        name="S1_Rao_Nozzle",
        color=cq.Color(0.22, 0.24, 0.28, 1.0),
    )

    z_s1_base = nozzle1_len - 0.18
    z_s1_fuel_bot = z_s1_base + thrust_skirt1
    s1_fuel = ellipsoidal_tank(r1 - 0.008, s1["fuel_cyl_len_m"], s1["dome_height_m"], z_s1_fuel_bot)

    z_s1_fuel_top = z_s1_fuel_bot + s1["fuel_cyl_len_m"] + 2.0 * s1["dome_height_m"]
    z_s1_ox_bot = z_s1_fuel_top + intertank1
    s1_ox = ellipsoidal_tank(r1 - 0.008, s1["ox_cyl_len_m"], s1["dome_height_m"], z_s1_ox_bot)
    z_s1_ox_top = z_s1_ox_bot + s1["ox_cyl_len_m"] + 2.0 * s1["dome_height_m"]

    if not cutaway_s2_only:
        assy.add(
            s1_fuel.translate((x_offset, 0.0, 0.0)),
            name="S1_Fuel_Tank",
            color=cq.Color(0.82, 0.84, 0.88, 1.0),
        )
        assy.add(
            s1_ox.translate((x_offset, 0.0, 0.0)),
            name="S1_Ox_Tank",
            color=cq.Color(0.76, 0.79, 0.84, 1.0),
        )

        # S1 outer aerodynamic skin, separation rings, and dual raceways
        s1_skin = outer_skin_cylinder(r1, z_s1_base, z_s1_ox_top + 0.12, skin_t=0.007, cutaway=False)
        assy.add(
            s1_skin.translate((x_offset, 0.0, 0.0)),
            name="S1_Airframe_Skin",
            color=cq.Color(0.95, 0.96, 0.98, 1.0),
        )
        assy.add(
            separation_ring(r1, z_s1_base + 0.04).translate((x_offset, 0.0, 0.0)),
            name="S1_Aft_Ring",
            color=cq.Color(0.18, 0.20, 0.24, 1.0),
        )
        assy.add(
            separation_ring(r1, z_s1_ox_top + 0.12).translate((x_offset, 0.0, 0.0)),
            name="S1_S2_Sep_Ring",
            color=cq.Color(0.18, 0.20, 0.24, 1.0),
        )

        for deg, tag in [(0.0, "A"), (180.0, "B")]:
            rw = avionics_raceway(
                r1,
                z_s1_base + 0.10,
                z_s1_ox_top + 0.06,
                width=0.085,
                depth=0.040,
                angle_deg=deg,
            )
            assy.add(
                rw.translate((x_offset, 0.0, 0.0)),
                name=f"S1_Raceway_{tag}",
                color=cq.Color(0.25, 0.28, 0.32, 1.0),
            )

        # S1 clustered COPV helium spheres in intertank bay
        bottles = clustered_copv_spheres(
            s1["he_bottle_vol_L"],
            r1,
            z_s1_fuel_top + 0.5 * intertank1,
            n_bottles=4,
        )
        for idx, sph in enumerate(bottles):
            assy.add(
                sph.translate((x_offset, 0.0, 0.0)),
                name=f"S1_COPV_{idx + 1}",
                color=cq.Color(0.85, 0.55, 0.15, 1.0),
            )

        # Tapered interstage frustum (S1 diameter -> S2 diameter)
        z_is_bot = z_s1_ox_top + 0.12
        z_is_top = z_is_bot + interstage_len
        frustum_prof = [
            (r1 - 0.008, z_is_bot),
            (r1, z_is_bot),
            (r2, z_is_top),
            (r2 - 0.008, z_is_top),
        ]
        frustum = cq.Workplane("XZ").polyline(frustum_prof).close().revolve(360.0, (0, 0, 0), (0, 1, 0))
        assy.add(
            frustum.translate((x_offset, 0.0, 0.0)),
            name="Interstage_Frustum",
            color=cq.Color(0.16, 0.18, 0.22, 1.0),
        )
    else:
        z_is_top = 1.0

    # Stage 2 assembly
    z_s2_sep = z_is_top
    assy.add(
        separation_ring(r2, z_s2_sep, height=0.07, flange_out=0.018).translate((x_offset, 0.0, 0.0)),
        name="S2_Sep_Ring",
        color=cq.Color(0.18, 0.20, 0.24, 1.0),
    )

    nozzle2 = rao_bell_nozzle(r_throat=0.046, area_ratio=45.0, bell_fraction=0.82, wall_t=0.005)
    nozzle2_exit_z = z_s2_sep - 0.55
    assy.add(
        nozzle2.translate((x_offset, 0.0, nozzle2_exit_z + 0.68)),
        name="S2_Vac_Rao_Nozzle",
        color=cq.Color(0.28, 0.30, 0.35, 1.0),
    )

    z_s2_fuel_bot = z_s2_sep + thrust_skirt2
    wall_t2 = 0.012 if cutaway_s2_only else None
    s2_fuel = ellipsoidal_tank(
        r2 - 0.007,
        s2["fuel_cyl_len_m"],
        s2["dome_height_m"],
        z_s2_fuel_bot,
        wall_t=wall_t2,
    )
    z_s2_fuel_top = z_s2_fuel_bot + s2["fuel_cyl_len_m"] + 2.0 * s2["dome_height_m"]
    z_s2_ox_bot = z_s2_fuel_top + intertank2
    s2_ox = ellipsoidal_tank(
        r2 - 0.007,
        s2["ox_cyl_len_m"],
        s2["dome_height_m"],
        z_s2_ox_bot,
        wall_t=wall_t2,
    )
    z_s2_ox_top = z_s2_ox_bot + s2["ox_cyl_len_m"] + 2.0 * s2["dome_height_m"]

    assy.add(
        s2_fuel.translate((x_offset, 0.0, 0.0)),
        name="S2_Fuel_Tank",
        color=cq.Color(0.20, 0.55, 0.85, 1.0),
    )
    assy.add(
        s2_ox.translate((x_offset, 0.0, 0.0)),
        name="S2_Ox_Tank",
        color=cq.Color(0.85, 0.32, 0.28, 1.0),
    )

    # S2 COPV helium sphere (present on R/R, absent on R/B)
    if s2["he_bottle_vol_L"] > 0.1:
        r_he2 = 0.5 * s2["he_bottle_sphere_dia_m"]
        he2 = cq.Workplane("XY").workplane(offset=z_s2_sep + 0.16).center(0.0, 0.0).sphere(r_he2)
        assy.add(
            he2.translate((x_offset, 0.0, 0.0)),
            name="S2_COPV_Helium",
            color=cq.Color(0.92, 0.65, 0.15, 1.0),
        )

    # S2 outer skin (half-sectioned in cutaway mode) + raceway
    s2_skin = outer_skin_cylinder(
        r2,
        z_s2_sep,
        z_s2_ox_top + 0.10,
        skin_t=0.005,
        cutaway=cutaway_s2_only,
    )
    assy.add(
        s2_skin.translate((x_offset, 0.0, 0.0)),
        name="S2_Airframe_Skin",
        color=cq.Color(0.94, 0.95, 0.97, 0.45 if cutaway_s2_only else 1.0),
    )
    rw2 = avionics_raceway(
        r2,
        z_s2_sep + 0.05,
        z_s2_ox_top + 0.05,
        width=0.060,
        depth=0.028,
        angle_deg=180.0,
    )
    assy.add(
        rw2.translate((x_offset, 0.0, 0.0)),
        name="S2_Raceway",
        color=cq.Color(0.25, 0.28, 0.32, 1.0),
    )

    # Payload adapter ring & tangent-ogive fairing
    z_paf = z_s2_ox_top + 0.10
    assy.add(
        separation_ring(r2, z_paf, height=0.06, flange_out=0.015).translate((x_offset, 0.0, 0.0)),
        name="Payload_Sep_Ring",
        color=cq.Color(0.18, 0.20, 0.24, 1.0),
    )
    fairing = ogive_fairing(
        r_base=r2,
        z_base=z_paf,
        cyl_len=0.45,
        nose_len=1.25,
        cutaway=cutaway_s2_only,
    )
    assy.add(
        fairing.translate((x_offset, 0.0, 0.0)),
        name="Payload_Fairing",
        color=cq.Color(0.96, 0.97, 0.99, 1.0),
    )
    return assy


def main() -> None:
    CAD_DIR.mkdir(parents=True, exist_ok=True)
    dims = json.loads(DIM_PATH.read_text())

    rr = build_vehicle(dims["RR_COPV"], x_offset=0.0, cutaway_s2_only=False)
    rb = build_vehicle(dims["RB_COPV_n1.30"], x_offset=0.0, cutaway_s2_only=False)

    rr.save(str(CAD_DIR / "vehicle_RR_COPV.step"))
    rr.toCompound().exportStl(str(CAD_DIR / "vehicle_RR_COPV.stl"))
    rb.save(str(CAD_DIR / "vehicle_RB_COPV_n1.30.step"))
    rb.toCompound().exportStl(str(CAD_DIR / "vehicle_RB_COPV_n1.30.stl"))

    side_by_side = cq.Assembly(name="Vehicles_Side_By_Side")
    side_by_side.add(build_vehicle(dims["RR_COPV"], x_offset=-1.35), name="RR_COPV")
    side_by_side.add(build_vehicle(dims["RB_COPV_n1.30"], x_offset=1.35), name="RB_COPV_n130")
    side_by_side.save(str(CAD_DIR / "vehicles_side_by_side.step"))

    cutaway = cq.Assembly(name="Stage2_Cutaway_Comparison")
    cutaway.add(build_vehicle(dims["RR_COPV"], x_offset=-0.95, cutaway_s2_only=True), name="RR_S2_Cutaway")
    cutaway.add(build_vehicle(dims["RB_COPV_n1.30"], x_offset=0.95, cutaway_s2_only=True), name="RB_S2_Cutaway")
    cutaway.save(str(CAD_DIR / "stage2_cutaway.step"))
    cutaway.toCompound().exportStl(str(CAD_DIR / "stage2_cutaway.stl"))

    print("Generated detailed CAD assemblies in:", CAD_DIR)


if __name__ == "__main__":
    main()
