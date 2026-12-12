# build-local.ps1 -- local wrapper around build-cn.ps1
#
# Injects the release-keystore password into TLW_KEYSTORE_PASSWORD and then
# forwards every remaining argument to build-cn.ps1 unchanged.
#
# The secret is NOT stored in this repository. It lives in
#   %LOCALAPPDATA%\TLW\keystore.dpapi
# encrypted with Windows DPAPI (CurrentUser scope): only this Windows user on
# this machine can decrypt it. This file is covered by .gitignore (*.local.ps1).
#
# Usage:
#   pwsh -File .\build-local.ps1 -CheckOnly          # verify secret + keystore
#   pwsh -File .\build-local.ps1 -Pkg "jp.goodsmile.touhoulostwordglobal_andr0id" `
#        -Label "TLW CN FPS Mod!" -Authority "tlw.fps.cn.coexist" `
#        -CnVersion "v1.5.2-20261210" -Out "out\TLW-global-1.58.0-cn-fps-coexist.apk"

param(
    [string]$JdkHome = "",
    [string]$KeyStore = "",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$blob = Join-Path $env:LOCALAPPDATA "TLW\keystore.dpapi"
if (-not (Test-Path -LiteralPath $blob)) {
    throw "keystore secret not found: $blob"
}

Add-Type -AssemblyName System.Security.Cryptography.ProtectedData
$enc = [IO.File]::ReadAllBytes($blob)
$raw = [Security.Cryptography.ProtectedData]::Unprotect(
    $enc, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
$env:TLW_KEYSTORE_PASSWORD = [Text.Encoding]::UTF8.GetString($raw)

if ($CheckOnly) {
    if (-not $KeyStore) { $KeyStore = "tlw-release.jks" }
    $ks = if ([IO.Path]::IsPathRooted($KeyStore)) { $KeyStore } else { Join-Path $here $KeyStore }
    $jdk = if ($JdkHome) { $JdkHome } elseif ($env:JAVA_HOME) { $env:JAVA_HOME } else { "D:\Android\Android Studio\jbr" }
    $keytool = Join-Path $jdk "bin\keytool.exe"
    & $keytool -list -keystore $ks -storetype PKCS12 -storepass $env:TLW_KEYSTORE_PASSWORD -alias tlw | Select-Object -First 3
    if ($LASTEXITCODE -ne 0) { throw "keystore check failed (wrong password or alias?)" }
    Write-Host ("keystore OK: {0} (alias tlw)" -f (Split-Path -Leaf $ks)) -ForegroundColor Green
    exit 0
}

$forward = @()
if ($KeyStore) { $forward += @("-KeyStore", $KeyStore) }
if ($JdkHome)  { $forward += @("-JdkHome", $JdkHome) }
if ($args)     { $forward += $args }

$pwshExe = (Get-Process -Id $PID).Path
Push-Location $here
try {
    & $pwshExe -NoProfile -File (Join-Path $here "build-cn.ps1") @forward
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($null -eq $code) { $code = 0 }
exit $code
