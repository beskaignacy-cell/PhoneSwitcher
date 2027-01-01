#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Sdk,
    [string]$Zig='zig',
    [string]$Output=(Join-Path $PSScriptRoot 'build')
)
$ErrorActionPreference='Stop'
$lib=Join-Path $Sdk 'lib\ScriptHookV.lib'
if (!(Test-Path -LiteralPath $lib -PathType Leaf)) { throw 'Set -Sdk to the Script Hook V SDK directory.' }
$common=@('c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-fno-exceptions','-fno-rtti','-nostdlib++')
[void][IO.Directory]::CreateDirectory($Output)
$root=(Get-Item -LiteralPath $Output).FullName
$test=Join-Path $root 'test-menu.exe'
$asi=Join-Path $root 'PhoneSwitcher.asi'
& $Zig @common -o $test "$PSScriptRoot\tests\menu.cpp" -luser32 -lkernel32
if ($LASTEXITCODE) {throw 'Failed to build tests.'}
$fixture=Join-Path $root ('test-' + [guid]::NewGuid().ToString('N'))
Copy-Item -LiteralPath "$PSScriptRoot\config" -Destination $fixture -Recurse
Copy-Item -LiteralPath "$PSScriptRoot\assets\previews" -Destination $fixture -Recurse
& $test $fixture
if ($LASTEXITCODE) {throw "Menu tests failed ($LASTEXITCODE)."}
if ([IO.Path]::GetDirectoryName($fixture) -eq $root -and ([IO.Path]::GetFileName($fixture) -match '^test-[a-f0-9]{32}$')) {
    Remove-Item -LiteralPath $fixture -Recurse -Force
}
& $Zig @common -shared -s -o $asi "$PSScriptRoot\src\main.cpp" $lib -luser32 -lkernel32
if ($LASTEXITCODE) {throw 'Failed to build PhoneSwitcher.asi.'}
Get-FileHash -LiteralPath $asi
