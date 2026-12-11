# Regulated vs. blowdown Stage-2 feed in a small pressure-fed launcher

A coupled sizing + trajectory trade study: **50 kg to a 500 x 500 km orbit**, two stages, pressure-fed **N2O4/MMH**, comparing a
regulated-helium upper stage (**R/R**) with a blowdown upper stage (**R/B**), including 3D CAD of both tank stacks.

> **Status: concept-level trade study, not a launcher design and not a novel result.** Pressure-fed vs. blowdown trades are
> long-established; the value here is a reproducible, openly documented version at one specific scale, with its failure modes recorded.

![GLOM by case](figures/fig_glom.png)

## Result
Closed gross liftoff mass (GLOM), T/W2 and Rb optimized per case (`results/results.txt`):

| Case | GLOM | vs R/R COPV |
|---|---|---|
| **R/R, COPV tanks** | **11,589 kg** | baseline |
| R/R, Al-Li tanks | 14,261 kg | +2,671 |
| R/B, COPV, n = 1.00 (isothermal) | 12,514 kg | +925 |
| R/B, COPV, n = 1.30 | 13,126 kg | +1,536 |
| R/B, COPV, n = 1.66 (adiabatic He) | 13,869 kg | +2,280 |

1. **Regulated feed wins at every polytropic exponent and every COPV allowable tested** (600 / 750 / 900 MPa).
2. **The margin is small compared with hardware uncertainty.** Each kilogram of Stage-2 dry mass costs ~80 kg of liftoff mass (77-83).
   Blowdown wins if the S2 regulator + helium + bottle system is ~**1.6x** my estimate (~11 kg heavier on a ~20 kg system).
3. Blowdown always chose the **least ullage the pressure floor allows**; the floor itself (4-7 bar) barely mattered.
4. Absolute masses are not a launcher estimate (payload fraction ~0.43%). Details and limits: [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).

## 3D CAD
| | |
|---|---|
| ![side by side](figures/cad_side_by_side.png) | ![cutaway](figures/cad_stage2_cutaway.png) |

- **Interactive viewer:** open `cad/viewer.html` in any browser (zero-dependency offline WebGL renderer with multi-part color shading; drag to rotate, scroll to zoom; side-by-side and Stage-2 cutaway).
- **Parametric-friendly files:** `cad/vehicles_side_by_side.step`, `cad/vehicle_*.step`, `cad/stage2_cutaway.step` import into Fusion 360, Onshape, FreeCAD, SolidWorks.
- **Meshes:** `cad/*.stl` for Blender / slicers.
- Dimensions are in `results/cad_dimensions.{md,csv,json}`. Propellant tanks, ullage volumes, and COPV pressurant volumes are sized directly by the solver (with Stage-1 helium packaged as 4 spherical bottles to clear the `1.25 m` airframe); Rao nozzles, outer airframe skins, separation rings, avionics raceways, and the ogive fairing are **representative visual geometry** not sized by the structural model.

- CAD solid volumes match the dimension sheet to 0.5-0.9%.

## Reproduce
```bash
pip install -r requirements.txt          # cadquery only needed for the CAD step
./run_all.sh fast                        # ~2 min: tests, R/R baselines, tables, CAD, viewer, Electron check
./run_all.sh                             # ~15 min single core: all blowdown sweeps, sensitivities, break-even, dt check
```
Committed outputs in `results/` were produced by these scripts; the fast path regenerates tables, CAD and the viewer from them.
The full sweep was run stage by stage while developing; `run_all.sh` chains the same commands.

## Repository layout
```
src/run_study.py          solver: mass model, 2-DOF ascent, closure, optimizer, built-in physics tests
src/make_outputs.py       tables (results.txt/csv) and GLOM figure from results_*.json
src/breakeven.py          feed-system mass multiplier at which blowdown wins
src/verify_dt.py          time-step convergence check
src/calibrate_electron.py ascent-physics check against Electron (see docs/CALIBRATION.md)
src/export_cad.py         tank / bottle dimension sheet from solver output
src/build_cad.py          CadQuery -> STEP, STL, previews
src/make_viewer.py        zero-dependency offline WebGL 3D viewer with part-level coloring

results/                  all solver outputs (JSON per run group, tables, dimension sheet, calibration text)
cad/                      STEP, STL, viewer.html
figures/                  PNGs
docs/                     ASSUMPTIONS.md, CALIBRATION.md, DEVELOPMENT_LOG.md
```

## Verification done
- Integrator: a circular orbit holds radius to < 1 mm over a period; a 10 s burn matches the rocket equation (310.0 vs 310.0 m/s).
- Time step: 4x smaller steps with steering re-optimized change required S2 propellant by 0.01-0.08%.
- Solver repeatability: +/-10-20 kg on ~11.6 t.
- Electron ascent check: ~1.76 km/s total ascent loss; predicted 171-321 kg payload vs. ~200 kg published, depending on an unpublished S2 dry mass (`docs/CALIBRATION.md`).

## What this does not show
No test of the pressure-fed mass model against flight hardware; no structural, thermal, slosh, stability (chugging), or toxicity analysis;
no blowdown Stage 1; no reliability credit for deleting a regulator (a mass-only objective prices that at zero).


## Provenance
The author defined the trade-study scope, coupled propulsion–trajectory architecture, pressure/structural assumptions, Electron calibration benchmarks, and parametric CAD layout. The Python solver, verification suite, CAD generation scripts, and WebGL viewer were implemented and refined iteratively with AI coding assistants (Claude, Anthropic; Gemini, Google) across six audit passes. Every error caught during iteration—including pressurant mass scaling, failed-trajectory clamping, edge-of-grid `T/W2` optima, and single-sphere COPV packaging constraints—is documented in [`docs/DEVELOPMENT_LOG.md`](docs/DEVELOPMENT_LOG.md). The author reviewed, executed, and verified all equations, solver outputs, and CAD artifacts in this repository.


## License
MIT. See `LICENSE`.
