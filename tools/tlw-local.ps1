#requires -Version 7
<#
.SYNOPSIS
  Read machine-local settings for TLW tooling (T0.3).

.DESCRIPTION
  Loads tlw.local.json (git-ignored, seeded from tlw.local.example.json) and exposes
  values through Get-TlwSetting. Search order: $env:TLW_CONFIG, tlw.local.json in the
  current directory or any parent, then the repository root.

.EXAMPLE
  . "$PSScriptRoot\tlw-local.ps1"
  $adb = Get-TlwSetting 'adb' 'adb'
  $pkg = Get-TlwSetting 'packages.coexist'
#>

$script:TlwConfigRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$script:TlwLocal = $null
$script:TlwDefaults = $null

function Read-TlwJson([string]$Path) {
    if ($Path -and (Test-Path -LiteralPath $Path)) {
        return Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
    }
    return $null
}

function Initialize-TlwLocal {
    if ($null -ne $script:TlwLocal) { return }

    $script:TlwDefaults = Read-TlwJson (Join-Path $script:TlwConfigRoot 'tlw.local.example.json')
    $script:TlwLocal = $script:TlwDefaults

    $candidates = @()
    if ($env:TLW_CONFIG) { $candidates += $env:TLW_CONFIG }
    $dir = (Get-Location).Path
    while ($dir) {
        $candidates += (Join-Path $dir 'tlw.local.json')
        $parent = Split-Path -Parent $dir
        if ($parent -eq $dir) { break }
        $dir = $parent
    }
    $candidates += (Join-Path $script:TlwConfigRoot 'tlw.local.json')

    foreach ($cand in $candidates) {
        $data = Read-TlwJson $cand
        if ($data) {
            $script:TlwLocal = $data
            return
        }
    }
}

function Get-TlwSetting {
    param(
        [Parameter(Mandatory)][string]$Name,
        $Default = $null
    )
    Initialize-TlwLocal
    foreach ($candidate in @($script:TlwLocal, $script:TlwDefaults)) {
        if ($null -eq $candidate) { continue }
        $node = $candidate
        $found = $true
        foreach ($part in $Name.Split('.')) {
            if ($null -eq $node) { $found = $false; break }
            $prop = $node.PSObject.Properties[$part]
            if ($null -eq $prop) { $found = $false; break }
            $node = $prop.Value
        }
        if ($found -and $null -ne $node -and "$node" -ne '') { return $node }
    }
    return $Default
}

function Get-TlwAdb {
    $adb = Get-TlwSetting 'adb'
    if ($adb -and (Test-Path -LiteralPath $adb)) { return $adb }
    if ($env:ADB -and (Test-Path -LiteralPath $env:ADB)) { return $env:ADB }
    $sdk = Get-TlwSetting 'toolchain.sdk'
    if ($sdk) {
        $cand = Join-Path $sdk 'platform-tools/adb.exe'
        if (Test-Path -LiteralPath $cand) { return $cand }
    }
    $found = Get-Command adb -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    throw '找不到 adb：请设置 tlw.local.json 的 adb，或环境变量 ADB'
}

function Get-TlwSerial {
    param([string]$Role = 'default')
    if ($Role -eq 'default') { return (Get-TlwSetting 'devices.default' '') }
    $values = Get-TlwSetting "devices.$Role"
    if ($values -is [string]) { return $values }
    if ($values -and $values.Count -gt 0) { return $values[0] }
    throw "tlw.local.json 中没有 devices.$Role"
}
