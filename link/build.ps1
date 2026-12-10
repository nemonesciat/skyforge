# Builds SkyforgeLink.dll (Release) and copies it to app\data\link, where Skyforge ships it from.
# Needs: Visual Studio 2022 with C++ (MSVC + its CMake and Ninja), vcpkg and CommonLibSSE-NG v20.0.0 (paths below).
# The build folder lives on E: (big: CommonLib and its packages). -Jobs keeps the PC's load down.
param(
    [string]$Vcpkg = 'E:\SkyforgeLink\vcpkg',
    [string]$CommonLib = 'E:\SkyforgeLink\CommonLibSSE-NG',
    [string]$Build = 'E:\SkyforgeLink\build',
    [int]$Jobs = 4
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * `
    -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw 'Visual Studio with C++ was not found.' }
if (-not (Test-Path "$Vcpkg\vcpkg.exe")) { & "$Vcpkg\bootstrap-vcpkg.bat" -disableMetrics; if ($LASTEXITCODE) { throw 'vcpkg bootstrap failed.' } }
$vcvars = "$vs\VC\Auxiliary\Build\vcvars64.bat"
$configure = "cmake -S `"$here`" -B `"$Build`" -G Ninja -DCMAKE_BUILD_TYPE=Release " +
    "-DCMAKE_TOOLCHAIN_FILE=`"$Vcpkg\scripts\buildsystems\vcpkg.cmake`" -DVCPKG_TARGET_TRIPLET=x64-windows-static " +
    "-DVCPKG_OVERLAY_PORTS=`"$CommonLib\cmake\ports`" -DCOMMONLIB_DIR=`"$CommonLib`""
$compile = "cmake --build `"$Build`" --target SkyforgeLink -j $Jobs"
$env:VCPKG_MAX_CONCURRENCY = "$Jobs"
$cache = Join-Path (Split-Path $Build) 'vcpkg-cache'           # (vcpkg's packages kept beside the build, not on C:)
New-Item -ItemType Directory -Force $cache | Out-Null
$env:VCPKG_DEFAULT_BINARY_CACHE = $cache
$env:PATH = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer;$env:PATH"   # (vcvars64 calls vswhere)
# (the tools write progress to stderr: Windows PowerShell would take each line for an error and stop)
$ErrorActionPreference = 'Continue'
cmd /c "`"$vcvars`" >nul 2>&1 && $configure && $compile 2>&1"
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($code) { throw "The build failed ($code)." }
$dll = Get-ChildItem -Path $Build -Recurse -Filter SkyforgeLink.dll | Select-Object -First 1
if (-not $dll) { throw 'SkyforgeLink.dll was not made.' }
$dest = Join-Path $here '..\app\data\link'
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item $dll.FullName $dest -Force
"Built: $($dll.FullName) ($([math]::Round($dll.Length / 1KB)) KB) -> $dest"
