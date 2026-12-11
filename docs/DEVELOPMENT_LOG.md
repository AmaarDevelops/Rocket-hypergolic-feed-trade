# Development log: what went wrong and how it was found

Kept deliberately. The headline result is only worth trusting because these were found and fixed.

1. **Early "passes" were hand-propagated chat numbers**, not solver output (the last one admitted this itself). Replaced by `src/run_study.py`.
2. **First script's R-vs-B comparison was decided by construction**: helium mass ~0.05 kg, inconsistent tank pressures, liner applied to one stage only, failed ascents clamped to a fixed 1,200 m/s trim.
3. **Closure on Stage-1 propellant sat on a feasibility cliff** (golden section failed). Outer variable changed to S2 propellant with S1 solved by root find.
4. **Root-find tolerance was tighter than steering-search noise** (S2 requirement changes ~1 kg per 100 kg of S1 propellant); many points silently "failed". Tolerance loosened, repeatability measured (+/-10-20 kg).
5. **Impulsive-burn exploit**: one sensitivity row found a 3.6 km/s, 314 s "impulsive" circularization burn. Added a 60 s validity rule.
6. **Earth-rotation steering bug** (`vt0 != 0` crashed S1). Gravity turn now uses air-relative velocity.
7. **Grid-edge optima** for T/W2 (1.3 / 1.8). Grid widened to 0.7-4.0; optima interior (1.4 / 2.0); GLOM moved <= 0.4%.
8. **Stale figure**: an early "~125 kg per kg" Stage-2 sensitivity came from superseded numbers; current value ~80 kg/kg (77-83).
9. Early sizing used Isp 300 s and one-line inert lumps; both changed and logged in `ASSUMPTIONS.md`.
