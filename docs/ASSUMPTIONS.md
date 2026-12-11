# Assumptions, constants, and what changed along the way

All constants live in `class P` in `src/run_study.py`. Values marked **GUESS** are not data.

| Item | Value | Basis |
|---|---|---|
| Mission | 50 kg to 500 x 500 km circular, no Earth-rotation credit (`vt0 = 0`) | design choice; `vt0 = 400` run in sensitivities |
| Propellants | N2O4 / MMH, O/F 1.65, bulk density 1161 kg/m3 | standard storable pair |
| Chamber / tank pressure | Pc = 15 bar, tank 19.5 bar (injector drop 20% Pc + 1.5 bar line) | design choice |
| Blowdown floor | Pc >= 6 bar (tank >= 8.7 bar); swept 4-7 bar | **GUESS** (chugging limit) |
| Isp S2 vac | 315 s | AJ10-class storable engines report ~316-319 s at ~8.6 bar; small-engine loss assumed. 300 s run in sensitivities |
| Isp S1 | 262 s SL / 295 s vac | same engine class, expansion ratio ~12 |
| Isp vs Pc (blowdown) | Isp ~ (Pc/15)^0.03 | **GUESS**; 0.15 run in sensitivities |
| S1 liftoff T/W | 1.35 | design choice |
| Tank model | hoop (SF 1.5) + minimum gauge + shell buckling (knockdown 0.35) + COPV liner 1.2 mm | same code for all stages and materials |
| COPV allowable | 900 MPa (600, 750 swept) | **GUESS**-grade; fiber-allowable knockdown not modeled |
| Al-Li allowable | 450 MPa, 2.0 mm minimum gauge | typical ultimate-stress basis |
| Helium system | 300 -> 30 bar bottle, 1.3x adiabatic penalty, PV/W 250 kJ/kg, regulator 6 kg (S1) / 4 kg (S2) | **GUESS**-grade (hardware masses) |
| Inerts | fairing 20, S2 avionics/battery/RCS/wiring/adapter 37, S1 fixed 16, plumbing 2% prop + 4-6 kg, structure 2.5-3% prop + 8-15, residuals 1.5%, interstage 10 kg + 3% of S2 mass | itemized; **GUESS**-grade |
| Engine mass | 11 kg + 0.7 kg/kN | **GUESS** |
| Flight | 2-DOF point mass, RK4, exponential atmosphere (H 8.5 km), Cd 0.35, impulsive burn 2 (rejected if > 60 s) | |

## Changed from the early chat passes (all in the tables above)
- S2 Isp 300 -> 315 s; S1 Isp ~265 avg -> 262/295; S1 liftoff T/W 1.40 -> 1.35.
- One-line inert lumps (22-26 kg) replaced by an itemized list. This was the largest source of early optimism.
- Safety factor on tank pressure restored; COPV liner applied to every composite tank, not only Stage 1.
- Failed ascents are reported as failures. Earlier code clamped them to a fixed trim delta-v.
- Stage-2 propellant is solved from the 500 km requirement, not fixed.

## Known limitations
1. Absolute masses are not a launcher estimate (payload fraction ~0.43%). Only the regulated-vs-blowdown ordering is the claim.
2. Stage 1 is regulated in every case; blowdown Stage 1 was not re-tested.
3. S1/S2 peak accelerations (~7 g) are unthrottled; buckling never governs a tank.
4. Steering is a 2-parameter family sitting near a failure boundary; objective is flat in S2 pitch rate. Treat GLOM as good to ~0.5%.
5. Solver repeatability ~ +/-10-20 kg on ~11.6 t; sensitivity runs at T/W2 = 0.9 are noisier (~2-3%).
6. CAD solids agree with the dimension sheet to 0.5-0.9% in volume (scaled-sphere domes). Layout in CAD is schematic.
