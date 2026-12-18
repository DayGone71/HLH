# Hanoch - local build
# Copies Hanoch's files into your Mapbase clone, builds only what changed,
# and installs the result into Steam\steamapps\sourcemods\hanoch.
#
# Usage: double-click build-local.bat, or
#   powershell -ExecutionPolicy Bypass -File build-local.ps1 [-Mapbase <path>] [-Rebuild]

param(
    [string]$Mapbase = '',
    [switch]$Rebuild
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

# Everything this script prints also goes to build-log.txt next to it,
# so Claude can read what happened (the file is git-ignored).
Start-Transcript -Path (Join-Path $root 'build-log.txt') -Force | Out-Null
trap { Write-Host "BUILD FAILED: $_" -ForegroundColor Red; Stop-Transcript | Out-Null; break }

# --- 1. Find the Mapbase clone ----------------------------------------------
if (-not $Mapbase) {
    foreach ($c in "$env:USERPROFILE\dev\mapbase", "$env:USERPROFILE\dev\source-sdk-2013", "$env:USERPROFILE\Documents\mapbase", 'C:\dev\mapbase', "$env:USERPROFILE\mapbase", (Join-Path (Split-Path $root) 'mapbase')) {
        if (Test-Path (Join-Path $c 'sp\src\vpc_scripts')) { $Mapbase = $c; break }
    }
}
if (-not $Mapbase -or -not (Test-Path (Join-Path $Mapbase 'sp\src\vpc_scripts'))) {
    throw "Mapbase clone not found. Looked in %USERPROFILE%\dev\mapbase, Documents\mapbase and C:\dev\mapbase. Run with -Mapbase <path>."
}
Write-Host "Mapbase: $Mapbase"
$mbSrc = Join-Path $Mapbase 'sp\src'

# --- 2. Find Visual Studio and pick a toolset -------------------------------
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { throw "Visual Studio not found (no vswhere.exe). Is it installed?" }
$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { $vsPath = & $vswhere -latest -products * -property installationPath }
if (-not $vsPath) { throw "No Visual Studio installation with C++ tools found." }
# Use the MSBuild that belongs to the Visual Studio WITH the C++ tools. With several
# Visual Studios installed, the newest one may not have C++ (its MSBuild then fails
# with "Microsoft.Cpp.Default.props was not found").
$msbuild = Get-ChildItem (Join-Path $vsPath 'MSBuild') -Recurse -Filter MSBuild.exe -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\Bin\\MSBuild\.exe$' } | Select-Object -First 1 -ExpandProperty FullName
if (-not $msbuild) { throw "MSBuild.exe not found in $vsPath" }
Write-Host "MSBuild: $msbuild"

# Toolsets live under VC\Tools\MSVC\<version>: 14.2x = v142 (VS2019), 14.3x/14.4x = v143 (VS2022)
$msvc = @()
foreach ($p in @($vsPath)) {   # only the Visual Studio whose MSBuild we use
    $d = Join-Path $p 'VC\Tools\MSVC'
    if (Test-Path $d) { $msvc += (Get-ChildItem $d -Directory).Name }
}
if ($msvc | Where-Object { $_ -match '^14\.(3|4)\d' }) { $toolset = 'v143'; $cond = 'VS2022' }
elseif ($msvc | Where-Object { $_ -match '^14\.2\d' }) { $toolset = 'v142'; $cond = 'VS2019' }
else { throw "Need the MSVC v143 or v142 C++ build tools (found: $($msvc -join ', ')). Add one in the Visual Studio Installer." }
Write-Host "Visual Studio: $vsPath"
Write-Host "Toolset: $toolset"

# --- 3. Copy Hanoch's files over Mapbase ------------------------------------
Write-Host "Copying Hanoch files..."
# Only Hanoch's own files are copied. Keep this list in step with the code:
# whole Hanoch folders, plus the few Mapbase files Hanoch changes.
$hanochDirs = @('sp\game\hanoch', 'sp\src\game\server\hanoch', 'sp\src\game\client\hanoch', 'sp\src\game\shared\hanoch')
$hanochFiles = @(
    'sp\src\game\client\client_episodic.vpc',
    'sp\src\game\client\hl2\c_weapon__stubs_hl2.cpp',
    'sp\src\game\server\server_episodic.vpc',
    'sp\src\game\server\server_hl2.vpc'
)
foreach ($d in $hanochDirs) {
    $from = Join-Path $root $d
    if (Test-Path $from) {
        & robocopy $from (Join-Path $Mapbase $d) /E /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "Copying $d failed ($LASTEXITCODE)" }
    }
}
foreach ($f in $hanochFiles) { Copy-Item (Join-Path $root $f) (Join-Path $Mapbase $f) -Force }
# Fill in any mod-folder files Hanoch doesn't have from Mapbase's template (never overwrites)
& robocopy (Join-Path $Mapbase 'sp\game\mod_episodic') (Join-Path $Mapbase 'sp\game\hanoch') /E /XC /XN /XO /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Filling the mod folder failed ($LASTEXITCODE)" }
Remove-Item (Join-Path $Mapbase 'sp\game\hanoch\resource\mod_episodic_english.txt') -ErrorAction SilentlyContinue

# --- 4. Turn on the toolset in Mapbase's VPC settings -----------------------
$vpcFile = Join-Path $mbSrc 'vpc_scripts\newer_vs_toolsets.vpc'
$text = Get-Content $vpcFile -Raw
$new = $text -replace '(?m)^(\$Conditional\s+VS20(15|17|19|22)\s+)"1"', '$1"0"'
$new = $new -replace "(?m)^(\`$Conditional\s+$cond\s+)`"0`"", '$1"1"'
if ($new -ne $text) { Set-Content $vpcFile $new -NoNewline -Encoding UTF8; $Rebuild = $true }

# --- 5. Registry key VPC needs when VS2013 isn't installed ------------------
$key = 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\10.0\Projects\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942}'
if (-not (Test-Path $key)) {
    Write-Host "Adding a one-time registry key VPC needs (Windows will ask for admin permission)..."
    $cmd = 'reg add "HKLM\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\10.0\Projects\{8BC9CEB8-8B4A-11D0-8D11-00A0C91BC942}" /v DefaultProjectExtension /t REG_SZ /d vcproj /f'
    Start-Process cmd.exe -ArgumentList "/c $cmd" -Verb RunAs -Wait
    if (-not (Test-Path $key)) { throw "The registry key was not added. Run build-local.bat again and accept the admin prompt." }
}

# --- 6. Generate projects (VPC skips this itself when nothing changed) ------
Write-Host "Generating project files..."
Push-Location $mbSrc
try {
    & .\devtools\bin\vpc.exe /episodic +game /mksln games.sln | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "VPC failed ($LASTEXITCODE)" }

    # --- 7. Build -------------------------------------------------------------
    $target = if ($Rebuild) { 'Rebuild' } else { 'Build' }
    Write-Host "Building ($target, Release)... the first build takes several minutes."
    # VPC's games.sln has no build configurations in it, and MSBuild silently
    # builds nothing from such a solution. So build each project it lists
    # directly: the libraries first, then client and server.
    $projects = Select-String -Path games.sln -Pattern '"([^"]+\.vcxproj)"' -AllMatches |
        ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value }
    $projects = @($projects | Where-Object { $_ -notlike 'game\*' }) + @($projects | Where-Object { $_ -like 'game\*' })
    if (-not $projects) { throw "No projects found in games.sln" }
    foreach ($proj in $projects) {
        Write-Host "  $proj"
        & $msbuild $proj -m -nologo -v:minimal "-t:$target" "-p:Configuration=Release;Platform=Win32;PlatformToolset=$toolset" | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Build failed in $proj. Claude can read build-log.txt." }
    }
    foreach ($dll in 'client.dll', 'server.dll') {
        $built = Join-Path $Mapbase "sp\game\hanoch\bin\$dll"
        if (-not (Test-Path $built)) { throw "$dll was not produced (expected at $built)." }
        Write-Host ("  {0} built {1}" -f $dll, (Get-Item $built).LastWriteTime)
    }
} finally { Pop-Location }

# --- 8. Install into sourcemods ---------------------------------------------
$sm = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SourceModInstallPath
if (-not $sm) { $sm = "${env:ProgramFiles(x86)}\Steam\steamapps\sourcemods" }
$dest = Join-Path $sm 'hanoch'
Write-Host "Installing to $dest ..."
& robocopy (Join-Path $Mapbase 'sp\game\hanoch') $dest /E /XF *.pdb /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Installing failed ($LASTEXITCODE). Is the game still running?" }

Write-Host ""
Write-Host "Done. Start Hanoch from Steam."
Stop-Transcript | Out-Null
