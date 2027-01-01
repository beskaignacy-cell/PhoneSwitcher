#requires -Version 5.1
<#
.SYNOPSIS
Read the 13 original phone slots from a local OPEN Enhanced mod archive.
.DESCRIPTION
Choose a new private destination for the local XML and one script texture.
The source archive is opened read-only. Keep these build inputs out of releases.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Archive,
    [Parameter(Mandatory)] [string] $CodeWalker,
    [Parameter(Mandatory)] [string] $Destination
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = (Get-Item -LiteralPath $Archive -Force).FullName
$cw = (Get-Item -LiteralPath $CodeWalker -Force).FullName
$dest = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if ([IO.Path]::GetFileName($source) -ne 'x64c.rpf' -or
    (Test-Path -LiteralPath (Join-Path ([IO.Path]::GetDirectoryName($source)) 'GTA5_Enhanced.exe'))) {
    throw 'Select the OPEN mods/x64c.rpf copy from a Story Mode profile.'
}
if (Test-Path -LiteralPath $dest) { throw 'Choose a new template directory.' }
if (![IO.File]::Exists([IO.Path]::Combine($cw, 'ShadersGen9Conversion.xml'))) {
    throw 'Select an Enhanced-compatible CodeWalker directory with ShadersGen9Conversion.xml.'
}
foreach ($dll in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') {
    [void][Reflection.Assembly]::LoadFrom([IO.Path]::Combine($cw, $dll))
}
$slots = @(
    'prop_npc_phone', 'prop_phone_ing', 'prop_player_phone_01',
    'prop_phone_ing_03', 'prop_phone_ing_03_lod', 'prop_phone_cs_frank',
    'prop_phone_ing_02', 'prop_phone_ing_02_lod', 'prop_npc_phone_02',
    'prop_amb_phone', 'p_amb_phone_01', 'p_cs_cam_phone', 'prop_player_phone_02'
)
$nested = 'x64c.rpf\levels\gta5\props\lev_des\lev_des.rpf'
$templates = @{}
$previous = [Environment]::CurrentDirectory
$guard = [IO.File]::OpenRead($source)
try {
    [Environment]::CurrentDirectory = $cw
    [CodeWalker.GameFiles.RpfManager]::IsGen9 = $true
    $root = [CodeWalker.GameFiles.RpfFile]::new($source, 'x64c.rpf')
    $root.ScanStructure([Action[string]]{ param($msg) }, [Action[string]]{ param($msg) throw $msg })
    $matchesFound = @($root.Children | Where-Object Path -eq $nested)
    if ($root.LastError -or $root.Encryption -ne 'OPEN' -or $matchesFound.Count -ne 1 -or
        $matchesFound[0].LastError -or $matchesFound[0].Encryption -ne 'OPEN') {
        throw 'Use an OPEN x64c.rpf mod copy containing an OPEN lev_des.rpf.'
    }
    $props = $matchesFound[0]
    foreach ($stem in $slots) {
        $name = "$stem.ydr"
        $entries = @($props.AllEntries | Where-Object Path -eq "$nested\$name")
        if ($entries.Count -ne 1 -or $entries[0] -isnot [CodeWalker.GameFiles.RpfResourceFileEntry] -or
            $entries[0].Version -ne 159) {
            throw "Expected one original GTA V Enhanced v159 drawable at $nested\$name."
        }
        $model = [CodeWalker.GameFiles.YdrFile]::new()
        $model.Load($props.ExtractFile($entries[0]), $entries[0])
        if (!$model.Drawable -or $model.Drawable.Name -ne "$stem.#dr" -or !$model.Drawable.AllModels.Length) {
            throw "Invalid drawable in $name. Choose a mod copy with the original phones."
        }
        # Do not let any texture names from the archive determine output paths.
        $xml = [CodeWalker.GameFiles.YdrXml]::GetXml($model, '')
        $doc = [xml]$xml
        if ($xml -match 'mia_hardware_' -or !$doc.SelectSingleNode('/Drawable/DrawableModelsHigh/Item/Geometries')) {
            throw "The phone in $name has already been replaced or is incompatible. Start from a mod copy with stock phone models."
        }
        if ($stem -eq 'prop_npc_phone') {
            $shaders = '/Drawable/ShaderGroup/Shaders'
            foreach ($param in 'DiffuseSampler', 'specularFresnel', 'specularFalloffMult', 'specularIntensityMult') {
                if (!$doc.SelectSingleNode("$shaders/Item[1]/Parameters/Item[@name='$param']")) {
                    throw "Missing $param in $name. Use original phone models and compatible CodeWalker shader data."
                }
            }
            if (!$doc.SelectSingleNode("$shaders/Item[3]/Parameters/Item[@name='DiffuseSampler']/Name[text()='script_rt_npcphone']")) {
                throw "Unexpected phone display shader in $name. Use a copy with original phones."
            }
        }
        if ($stem -eq 'prop_phone_cs_frank') {
            $node = $doc.SelectSingleNode("/Drawable/ShaderGroup/TextureDictionary/Item[Name='script_rt_npcphone' and Usage='SCRIPT' and FileName='script_rt_npcphone.dds']")
            if (!$node) { throw "Missing original script texture in $name." }
            $textures = @($model.Drawable.ShaderGroup.TextureDictionary.Textures.data_items | Where-Object Name -eq 'script_rt_npcphone')
            if ($textures.Count -ne 1) { throw "Invalid script texture in $name." }
            $dds = [CodeWalker.Utils.DDSIO]::GetDDSFile($textures[0])
            if (!$dds -or $dds.Length -le 128) { throw "Could not export the script texture in $name." }
        }
        $templates[$name] = $xml
    }
} finally {
    $guard.Dispose()
    [Environment]::CurrentDirectory = $previous
}
[void][IO.Directory]::CreateDirectory($dest)
foreach ($name in $templates.Keys) {
    [IO.File]::WriteAllText([IO.Path]::Combine($dest, "$name.xml"), $templates[$name])
}
$folder = [IO.Path]::Combine($dest, 'prop_phone_cs_frank.ydr')
[void][IO.Directory]::CreateDirectory($folder)
[IO.File]::WriteAllBytes([IO.Path]::Combine($folder, 'script_rt_npcphone.dds'), $dds)
Write-Output "Exported $($templates.Count) local templates and the cutscene display texture to $dest."
