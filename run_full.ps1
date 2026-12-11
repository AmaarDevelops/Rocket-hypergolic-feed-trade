param(
    [ValidateSet("fast", "full")]
    [string]$Mode = "full"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "==> Running in mode: $Mode"

if ($Mode -eq "fast") {
    Write-Host "==> [1/6] Running unit tests & R/R baselines..."
    python src/run_study.py --fast

    Write-Host "==> [2/6] Running Electron ascent calibration check..."
    python src/calibrate_electron.py

    Write-Host "==> [3/6] Regenerating tables and GLOM figure..."
    python src/make_outputs.py

    Write-Host "==> [4/6] Exporting CAD dimension sheet..."
    python src/export_cad.py

    Write-Host "==> [5/6] Building 3D CAD STEP/STL assemblies..."
    python src/build_cad.py

    Write-Host "==> [6/6] Building offline WebGL viewer & rendering static CAD PNGs..."
    python src/make_viewer.py
    python src/render_cad_figures.py
}
else {
    Write-Host "==> [1/8] Running full trade-study sweeps & sensitivity matrix..."
    python src/run_study.py

    Write-Host "==> [2/8] Running feed-system breakeven multiplier sweep..."
    python src/breakeven.py

    Write-Host "==> [3/8] Running time-step convergence check..."
    python src/verify_dt.py

    Write-Host "==> [4/8] Running Electron ascent calibration check..."
    python src/calibrate_electron.py

    Write-Host "==> [5/8] Regenerating tables and GLOM figure..."
    python src/make_outputs.py

    Write-Host "==> [6/8] Exporting CAD dimension sheet..."
    python src/export_cad.py

    Write-Host "==> [7/8] Building 3D CAD STEP/STL assemblies..."
    python src/build_cad.py

    Write-Host "==> [8/8] Building offline WebGL viewer & rendering static CAD PNGs..."
    python src/make_viewer.py
    python src/render_cad_figures.py
}

Write-Host "==> Done. Updated outputs in results/, cad/, and figures/."
