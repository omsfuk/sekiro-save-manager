$ErrorActionPreference = 'Stop'

$projectRoot = $PSScriptRoot
$specPath = Join-Path $projectRoot 'SekiroSaveManager.spec'

Push-Location $projectRoot
try {
    & python -m PyInstaller `
        --noconfirm `
        --distpath (Join-Path $projectRoot 'dist') `
        --workpath (Join-Path $projectRoot 'build\onefile') `
        $specPath

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE."
    }

    $outExe = Join-Path $projectRoot 'dist\SekiroSaveManager.exe'
    if (-not (Test-Path -LiteralPath $outExe)) {
        throw "Expected single-file executable not found: $outExe"
    }

    # Ensure the built executable always carries normal Medium integrity even if workspace ACLs drift.
    & icacls $outExe /setintegritylevel Medium | Out-Null
    $aclReport = (& icacls $outExe | Out-String)
    if ($aclReport -match 'Low Mandatory Level') {
        throw "Built executable still has Low Mandatory Level:`n$aclReport"
    }
}
finally {
    Pop-Location
}
