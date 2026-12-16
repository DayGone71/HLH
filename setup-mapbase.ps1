# Hanoch - one-time setup
# Downloads Mapbase (pinned version) and fills in every file this folder
# does not already have. Files that are already here (the Hanoch changes)
# are never overwritten, so it is safe to run again.
#
# Run it by double-clicking setup-mapbase.bat, or from PowerShell:
#   powershell -ExecutionPolicy Bypass -File setup-mapbase.ps1

$ErrorActionPreference = 'Stop'
$sha  = 'aa8ea106951985ecd578dc781718e4858389b077'
$root = $PSScriptRoot
$tmp  = Join-Path $env:TEMP "hanoch-mapbase-$sha"
$zip  = "$tmp.zip"

$done = Join-Path $tmp '.unpacked'
$src  = Join-Path $tmp "source-sdk-2013-$sha"

if (-not (Test-Path $done)) {
    if (-not (Test-Path $zip)) {
        Write-Host "Downloading Mapbase (about 350-400 MB, no progress bar; can take 5-20 minutes)..."
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest "https://codeload.github.com/mapbase-source/source-sdk-2013/zip/$sha" -OutFile "$zip.part"
        Move-Item "$zip.part" $zip
    }

    Write-Host "Unpacking (this can take a few minutes)..."
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    New-Item -ItemType Directory -Path $tmp | Out-Null
    $ok = $true
    if (Get-Command tar.exe -ErrorAction SilentlyContinue) {
        tar.exe -xf $zip -C $tmp
        if ($LASTEXITCODE -ne 0) { $ok = $false }
    } else {
        try { Expand-Archive -Path $zip -DestinationPath $tmp } catch { $ok = $false }
    }

    # Sanity check: these must exist in a complete download
    foreach ($p in 'sp\src\vpc_scripts', 'sp\src\tier1', 'sp\src\vstdlib', 'sp\src\game\server') {
        if (-not (Test-Path (Join-Path $src $p))) { $ok = $false }
    }
    if (-not $ok) {
        Remove-Item $zip -Force -ErrorAction SilentlyContinue
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
        throw "The Mapbase download was incomplete or damaged. It has been deleted; please run setup again."
    }
    New-Item -ItemType File -Path $done | Out-Null
}

function Fill([string]$from, [string]$to, [string[]]$extra = @()) {
    # /XC /XN /XO = skip files that already exist, so Hanoch's versions win
    $rcArgs = @($from, $to, '/E', '/XC', '/XN', '/XO', '/NFL', '/NDL', '/NJH', '/NJS', '/NP') + $extra
    & robocopy @rcArgs | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE) copying $from" }
}

Write-Host "Copying the Source SDK 2013 Singleplayer code..."
Fill (Join-Path $src 'sp') (Join-Path $root 'sp') @('/XD', 'mod_episodic')

Write-Host "Creating the Hanoch mod folder..."
Fill (Join-Path $src 'sp\game\mod_episodic') (Join-Path $root 'sp\game\hanoch')
$old = Join-Path $root 'sp\game\hanoch\resource\mod_episodic_english.txt'
if (Test-Path $old) { Remove-Item $old }

foreach ($f in 'LICENSE', 'README', 'thirdpartylegalnotices.txt') {
    $dst = Join-Path $root $f
    $from = Join-Path $src $f
    if ((Test-Path $from) -and -not (Test-Path $dst)) { Copy-Item $from $dst }
}

Write-Host ""
Write-Host "Done. You can delete $tmp and $zip if you like."
