# Produce fast gallery previews and contact sheets without changing the 4K PNGs.
param(
    [string]$Folder = (Join-Path $PSScriptRoot '../../Oak/scan'),
    [string[]]$Rings = @('roots','forks','eye','high','crown','zenith','up'),
    [switch]$Watch
)
$ErrorActionPreference = 'Stop'
$Folder = (Resolve-Path -LiteralPath $Folder).Path
$Preview = Join-Path $Folder 'preview'
New-Item -ItemType Directory -Force -Path $Preview | Out-Null
$expected = @{ eye=24; high=16; crown=8; zenith=1; roots=12; forks=12; up=8 }
function Test-CompleteFrame([string]$FileName) {
    if (!(Test-Path -LiteralPath $FileName)) { return $false }
    try {
        $stream=[IO.File]::Open($FileName, 'Open', 'Read', 'ReadWrite')
        if ($stream.Length -lt 40) { return $false }
        $bytes=[byte[]]::new(8)
        $stream.Position=16
        [void]$stream.Read($bytes,0,8)
        if ([BitConverter]::ToString($bytes) -ne '00-00-0F-00-00-00-08-70') { throw "Unexpected size of $FileName" }
        $stream.Position=$stream.Length-8
        [void]$stream.Read($bytes,0,8)
        return [BitConverter]::ToString($bytes) -eq '49-45-4E-44-AE-42-60-82'
    } catch [IO.IOException] {
        return $false
    } finally {
        if ($stream) { $stream.Dispose() }
    }
}
foreach ($ring in $Rings) {
    if (!$expected.ContainsKey($ring)) { throw "Unknown view $ring" }
    $count = $expected[$ring]
    foreach ($i in 0..($count-1)) {
        $id = '{0}_{1:D2}' -f $ring,$i
        $png = Join-Path $Folder "$id.png"
        $jpg = Join-Path $Preview "$id.jpg"
        $limit = [DateTime]::UtcNow.AddMinutes(8)
        while (!(Test-CompleteFrame $png)) {
            if (!$Watch -or [DateTime]::UtcNow -gt $limit) { throw "Missing or incomplete frame $id" }
            Start-Sleep -Seconds 3
        }
        if ((Test-Path -LiteralPath $jpg) -and (Get-Item -LiteralPath $jpg).LastWriteTimeUtc -gt (Get-Item -LiteralPath $png).LastWriteTimeUtc) { continue }
        & ffmpeg -loglevel error -y -threads 1 -filter_threads 1 -i $png -vf 'scale=1280:720:flags=lanczos' -q:v 2 -frames:v 1 -threads 1 $jpg
        if ($LASTEXITCODE) { throw "Preview failed for $id" }
    }
    $cols = if ($count -eq 1) { 1 } else { 4 }
    $rows = $count / $cols
    $sequence = Join-Path $Preview "${ring}_%02d.jpg"
    $sheet = Join-Path $Preview "$ring.jpg"
    & ffmpeg -loglevel error -y -threads 1 -filter_threads 1 -i $sequence -vf "scale=560:315,tile=${cols}x${rows}:padding=3:color=white" -q:v 2 -frames:v 1 -threads 1 $sheet
    if ($LASTEXITCODE) { throw "Contact sheet failed for $ring" }
    Write-Output "$ring completed ($count)"
}
