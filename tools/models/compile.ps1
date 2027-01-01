#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $CodeWalker,
    [Parameter(Mandatory)] [string] $BuildDir
)

$ErrorActionPreference = 'Stop'
$cw = (Resolve-Path -LiteralPath $CodeWalker).ProviderPath
$work = (Resolve-Path -LiteralPath $BuildDir).ProviderPath
$previousDirectory = [Environment]::CurrentDirectory

try {
    [Environment]::CurrentDirectory = $cw
    foreach ($dll in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') {
        [void][Reflection.Assembly]::LoadFrom((Join-Path $cw $dll))
    }
    [CodeWalker.GameFiles.RpfManager]::IsGen9 = $true
    [CodeWalker.GameFiles.GameFileCache]::EnsureShadersGen9ConversionData()
    if (![CodeWalker.GameFiles.GameFileCache]::ShadersGen9ConversionData.Count) {
        throw 'Missing Enhanced shader definitions in CodeWalker.'
    }

    $styles = Get-ChildItem -LiteralPath "$work\gen" -Directory
    if (!$styles) { throw 'No generated XML files. Run build.py first.' }
    foreach ($folder in $styles) {
        $id = $folder.Name
        $out = "$work\variants\$id"
        [void][IO.Directory]::CreateDirectory($out)
        $templates = @(Get-ChildItem -LiteralPath $folder.FullName -File -Filter '*.ydr.xml')
        foreach ($template in $templates) {
            $name = $template.BaseName
            $src = Join-Path $folder.FullName $name
            $doc = [xml][IO.File]::ReadAllText($template.FullName)
            $model = [CodeWalker.GameFiles.XmlYdr]::GetYdr($doc, $src)
            $bytes = $model.Save()
            if ([BitConverter]::ToInt32($bytes, 4) -ne 159) {
                throw "Incorrect resource version for $id/$name."
            }

            # Load the generated binary back and export it for verify.py.
            $file = [CodeWalker.GameFiles.YdrFile]::new()
            $file.Load($bytes)
            $dest = "$work\verified\$id\$name"
            [void][IO.Directory]::CreateDirectory($dest)
            $exported = [CodeWalker.GameFiles.YdrXml]::GetXml($file, $dest)
            [IO.File]::WriteAllText("$dest.xml", $exported)
            foreach ($node in $doc.SelectNodes('/Drawable/ShaderGroup/TextureDictionary/Item/FileName')) {
                $filename = $node.InnerText
                $expected = [IO.File]::ReadAllBytes("$src\$filename")
                $actual = [IO.File]::ReadAllBytes("$dest\$filename")
                # DDS exporters can reformat the header. Check the full payload, including mips.
                [Array]::Clear($actual, 0, 128)
                [Array]::Clear($expected, 0, 128)
                if ([Convert]::ToBase64String($actual) -cne [Convert]::ToBase64String($expected)) {
                    throw "Mismatched texture $id/$name/$filename."
                }
            }
            [IO.File]::WriteAllBytes("$out\$name", $bytes)
        }
        Write-Output "$id compiled and reloaded $($templates.Count) models"
    }
}
finally {
    [Environment]::CurrentDirectory = $previousDirectory
}
