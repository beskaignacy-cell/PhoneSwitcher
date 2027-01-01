#requires -Version 5.1
<#
.SYNOPSIS
Build a separate GTA V Enhanced x64c.rpf with the requested story-mode phone assignments.
.DESCRIPTION
Run with the game closed, using an existing OPEN mod archive and a trusted CodeWalker
installation with the Gen9 shader conversion data. Each variant folder must contain
the YDR files for the slots that use it.
The [Phones] section must set Michael, Franklin, Trevor and NPC to variant folder IDs.
The output is published only after verifying all thirteen resources in a fresh read.
.EXAMPLE
pwsh -NoProfile -File ./tools/Apply-Phones.ps1 -Archive ./base/x64c.rpf -CodeWalker ./CodeWalker -Variants ./variants -Selection ./PhoneSwitcher.ini -Destination ./build/x64c.rpf
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Archive,
    [Parameter(Mandatory)] [string] $CodeWalker,
    [Parameter(Mandatory)] [string] $Variants,
    [Parameter(Mandatory)] [string] $Selection,
    [Parameter(Mandatory)] [string] $Destination
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$nested = 'x64c.rpf\levels\gta5\props\lev_des\lev_des.rpf'
$slots = [ordered]@{
    Michael  = @('prop_phone_ing', 'prop_player_phone_01')
    Franklin = @('prop_phone_ing_03', 'prop_phone_ing_03_lod', 'prop_phone_cs_frank')
    Trevor   = @('prop_phone_ing_02', 'prop_phone_ing_02_lod')
    NPC      = @('prop_npc_phone', 'prop_npc_phone_02', 'prop_amb_phone',
                 'p_amb_phone_01', 'p_cs_cam_phone', 'prop_player_phone_02')
}

function Read-Assignments([string] $Path) {
    $values = @{}
    $phones = $false
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        $text = ($line -replace '[;#].*$', '').Trim()
        if (!$text) { continue }
        if ($text.StartsWith('[')) {
            $phones = $text -eq '[Phones]'
            continue
        }
        if (!$phones) { continue }
        if ($text -notmatch '^([A-Za-z]+)\s*=\s*([A-Za-z0-9][A-Za-z0-9_-]{0,63})$') {
            throw 'Invalid assignment in [Phones]. Use a character name and a simple variant ID.'
        }
        $role = $Matches[1]
        if (!$slots.Contains($role)) { throw "Unknown phone slot: $role" }
        if ($values.ContainsKey($role)) { throw "Duplicate phone slot: $role" }
        $values[$role] = $Matches[2]
    }
    foreach ($role in $slots.Keys) {
        if (!$values.ContainsKey($role)) { throw "Missing [Phones] assignment: $role" }
    }
    return $values
}

function Open-PhoneArchive([string] $Path) {
    $root = [CodeWalker.GameFiles.RpfFile]::new($Path, 'x64c.rpf')
    $root.ScanStructure([Action[string]]{ param($msg) }, [Action[string]]{ param($msg) throw $msg })
    $found = @($root.Children | Where-Object Path -eq $nested)
    if ($root.LastError -or $found.Count -ne 1 -or $found[0].LastError) {
        throw 'Missing or invalid lev_des.rpf in the supplied mod archive.'
    }
    if ($root.Encryption -ne 'OPEN' -or $found[0].Encryption -ne 'OPEN') {
        throw 'Both archives must already be editable OPEN mod copies.'
    }
    return $found[0]
}

function Get-PhoneEntry($Container, [string] $Name) {
    $found = @($Container.AllEntries | Where-Object Name -eq $Name)
    if ($found.Count -ne 1 -or $found[0] -isnot [CodeWalker.GameFiles.RpfResourceFileEntry] -or
        $found[0].Version -ne 159 -or $found[0].Path -ne "$nested\$Name") {
        throw "Expected one Enhanced YDR v159 at $nested\$Name"
    }
    return $found[0]
}

function Test-PhoneModel($Model, [string] $Name) {
    $expected = [IO.Path]::GetFileNameWithoutExtension($Name) + '.#dr'
    if (!$Model.Drawable -or $Model.Drawable.Name -ne $expected -or !$Model.Drawable.AllModels.Length) {
        throw "Invalid drawable or wrong target slot for $Name"
    }
}

function Read-Variant([string] $Id, [string] $Name) {
    $dir = [IO.Path]::Combine($library, $Id)
    $path = [IO.Path]::Combine($dir, $Name)
    foreach ($item in $dir, $path) {
        if ([IO.File]::GetAttributes($item) -band [IO.FileAttributes]::ReparsePoint) {
            throw "Linked variant path is not allowed: $item"
        }
    }
    $bytes = [IO.File]::ReadAllBytes($path)
    if ($bytes.Length -le 16 -or [Text.Encoding]::ASCII.GetString($bytes, 0, 4) -cne 'RSC7' -or
        [BitConverter]::ToUInt32($bytes, 4) -ne 159) {
        throw "Expected an Enhanced RSC7 v159 model: $path"
    }
    $model = [CodeWalker.GameFiles.YdrFile]::new()
    $model.Load($bytes)
    Test-PhoneModel $model $Name
    $body = [byte[]]::new($bytes.Length - 16)
    [Buffer]::BlockCopy($bytes, 16, $body, 0, $body.Length)
    return @{
        Bytes = $bytes
        SystemFlags = [BitConverter]::ToUInt32($bytes, 8)
        GraphicsFlags = [BitConverter]::ToUInt32($bytes, 12)
        Payload = [CodeWalker.GameFiles.ResourceBuilder]::Decompress($body)
    }
}

$source = (Get-Item -LiteralPath $Archive -Force).FullName
$library = (Get-Item -LiteralPath $Variants -Force).FullName
$cw = (Get-Item -LiteralPath $CodeWalker -Force).FullName
$ini = (Get-Item -LiteralPath $Selection -Force).FullName
$dest = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
$parent = [IO.Path]::GetDirectoryName($dest)
if ([IO.Path]::GetFileName($source) -ne 'x64c.rpf' -or [IO.Path]::GetFileName($dest) -ne 'x64c.rpf' -or
    [IO.Path]::GetDirectoryName($source) -eq $parent -or (Test-Path -LiteralPath $dest)) {
    throw 'Choose a new x64c.rpf in a separate output directory. Existing files are never replaced.'
}
if ([IO.File]::Exists((Join-Path $parent 'GTA5_Enhanced.exe'))) {
    throw 'Choose a staging folder outside the game installation.'
}
$choices = Read-Assignments $ini
if (![IO.File]::Exists([IO.Path]::Combine($cw, 'ShadersGen9Conversion.xml'))) {
    throw 'Missing ShadersGen9Conversion.xml in the CodeWalker folder.'
}
foreach ($dll in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') {
    [void][Reflection.Assembly]::LoadFrom([IO.Path]::Combine($cw, $dll))
}
[CodeWalker.GameFiles.RpfManager]::IsGen9 = $true

# Cache the exact input bytes before making the large working copy.
$models = @{}
foreach ($role in $slots.Keys) {
    $id = $choices[$role]
    foreach ($stem in $slots[$role]) {
        $name = $stem + '.ydr'
        $models.Add($name, (Read-Variant $id $name))
    }
}

$stage = [IO.Path]::Combine($parent, '.phones-' + [Guid]::NewGuid().ToString('N') + '.rpf')
$guard = [IO.File]::OpenRead($source)
try {
    $before = Open-PhoneArchive $source
    foreach ($name in $models.Keys) {
        $entry = Get-PhoneEntry $before $name
        $original = [CodeWalker.GameFiles.YdrFile]::new()
        $original.Load($before.ExtractFile($entry), $entry)
        Test-PhoneModel $original $name
    }
    [void][IO.Directory]::CreateDirectory($parent)
    $output = [IO.File]::Open($stage, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        try { $guard.CopyTo($output, 1MB) } finally { $output.Dispose() }
        $working = Open-PhoneArchive $stage
        foreach ($name in ($models.Keys | Sort-Object)) {
            $entry = Get-PhoneEntry $working $name
            $null = [CodeWalker.GameFiles.RpfFile]::CreateFile($entry.Parent, $name, $models[$name].Bytes, $true)
        }

        # Compare resource pages, including every embedded texture, after reopening the file.
        $after = Open-PhoneArchive $stage
        if ($after.Parent.GrandTotalFileCount -ne $before.Parent.GrandTotalFileCount -or
            $after.Parent.GrandTotalRpfCount -ne $before.Parent.GrandTotalRpfCount -or
            $after.AllEntries.Count -ne $before.AllEntries.Count) {
            throw 'Archive entry counts changed during replacement.'
        }
        foreach ($name in $models.Keys) {
            $item = $models[$name]
            $entry = Get-PhoneEntry $after $name
            $raw = $after.ExtractFile($entry)
            if ($entry.SystemFlags.Value -ne $item.SystemFlags -or
                $entry.GraphicsFlags.Value -ne $item.GraphicsFlags -or
                $raw.Length -ne $item.Payload.Length -or
                [Convert]::ToBase64String($raw) -cne [Convert]::ToBase64String($item.Payload)) {
                throw "Resource verification failed for $name"
            }
            $verified = [CodeWalker.GameFiles.YdrFile]::new()
            $verified.Load($raw, $entry)
            Test-PhoneModel $verified $name
        }
        [IO.File]::Move($stage, $dest)
    } finally {
        if ([IO.File]::Exists($stage)) { [IO.File]::Delete($stage) }
    }
} finally {
    $guard.Dispose()
}
Write-Output "Verified $($models.Count) Enhanced phone models in $dest"
