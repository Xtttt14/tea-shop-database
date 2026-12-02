$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$url = 'http://127.0.0.1:5000'
$siteMarker = '<small>CHAXU '
$ready = $false
try {
    $page = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 2
    $ready = $page.StatusCode -eq 200 -and $page.Content.Contains($siteMarker)
} catch {}
if (-not $ready) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.env'))) {
        throw 'Missing .env. Configure SQL Server before starting the site.'
    }
    $python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        $python = (Get-Command python -ErrorAction Stop).Source
    }
    $logs = Join-Path $PSScriptRoot '.runtime'
    New-Item -ItemType Directory -Path $logs -Force | Out-Null
    $process = Start-Process -FilePath $python -ArgumentList 'serve.py' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'site.out.log') -RedirectStandardError (Join-Path $logs 'site.err.log')
    $process.Id | Set-Content -LiteralPath (Join-Path $logs 'site.pid')
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Milliseconds 300
        try {
            $page = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 1
            $ready = $page.StatusCode -eq 200 -and $page.Content.Contains($siteMarker)
        } catch {}
        if ($ready) { break }
    }
    if (-not $ready) { throw "Site failed to start. Check $logs\site.err.log" }
}
Start-Process $url
