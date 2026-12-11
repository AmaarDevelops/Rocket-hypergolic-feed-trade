# Calibration against Rocket Lab Electron (ascent physics only)

`src/calibrate_electron.py` -> `results/calibration_electron.txt`

## Why Electron, and what this can and cannot test
Electron is pump-fed LOX/RP-1, so it says nothing about the pressure-fed feed-system comparison. It does test the ascent and
closure code (gravity/drag/steering losses, two-impulse circularization) against a flying small launcher.

## Inputs
| Quantity | Value | Source (retrieved Dec 2026) |
|---|---|---|
| Liftoff mass | 12.5-13 t | rocketlabcorp.com/launch/electron ; Wikipedia "Rocket Lab Electron" |
| S1 Isp / liftoff thrust | 311 s / 190 kN | rocketlabcorp.com/launch |
| S2 Isp / thrust | 343 s / 25.8 kN | rocketlabcorp.com/launch/electron |
| S2 propellant | ~2,000 kg | Rocket Lab mission pages (supercluster.com launch descriptions) |
| Fairing | 44 kg | Wikipedia "Rocket Lab Electron" |
| Payload | ~200 kg to 500 km SSO ("updated"); 300 kg to LEO (orbit unspecified) | Wikipedia; rocketlabcorp.com |
| **S1 dry mass 900 kg** | **assumed** | secondary source only (Politecnico di Torino microlauncher design paper citing the user guide) |
| **S1 propellant 9,300 kg** | **assumed** | chosen so liftoff mass ~12.7 t |
| **S2 dry mass** | **swept 200-350 kg** | not found in primary sources |

S1 vacuum Isp was set to 325 s by scaling the published 311 s by the vacuum/sea-level thrust ratio (234/224 kN).

## Result (500 km circular, `vt0 = 0`)
| S2 dry | predicted payload |
|---|---|
| 200 kg | 321 kg |
| 250 kg | 271 kg |
| 300 kg | 221 kg |
| 350 kg | 171 kg |

- The published ~200 kg is matched at S2 dry ~300-330 kg, which is plausible but unverified.
- Ideal delta-v of this vehicle is 9.37 km/s, i.e. ~1.76 km/s of gravity + drag + steering loss above the 7.61 km/s orbital speed.
- With 400 m/s Earth-rotation credit the same vehicle gives ~323 kg, similar to the published 300 kg LEO figure.

## Interpretation
- 100 m/s of ascent-loss error moves payload by only ~30-40 kg, and the S2 dry-mass uncertainty is +/-50 kg or more, so this check
  excludes gross errors but cannot resolve loss errors below roughly 300 m/s.
- S1 inert fraction: Electron ~9.7% of propellant (assumed 900/9300) vs. 12.3% for my pressure-fed COPV S1 (about 10.6% after removing
  the helium system a pump-fed stage does not need). Right direction and size; not validation.
- The pressure-fed mass model (helium, regulator, thick-wall tanks) is **not** calibrated. A pressure-fed upper stage with published masses
  would be needed; none was found.
