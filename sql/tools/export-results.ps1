param([Parameter(Mandatory=$true)][string]$RunDirectory)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$run = (Resolve-Path -LiteralPath $RunDirectory).Path
$allowedRoot = [IO.Path]::GetFullPath((Join-Path $root 'result/generated/stage1')) + [IO.Path]::DirectorySeparatorChar
if (-not $run.StartsWith($allowedRoot,[StringComparison]::OrdinalIgnoreCase)) { throw 'Run directory must be inside result/generated/stage1.' }
$manifest = Get-Content -LiteralPath (Join-Path $run 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($manifest.status -ne 'PASSED') { throw 'SQL verification has not passed.' }
# Screenshots are real headless browser captures of verbatim SQL output pages, not SSMS images.
$browserCandidates = @('C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
$browser = $browserCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $browser) { throw 'Chrome or Edge is required to capture the result pages.' }
$shots = Join-Path $run 'screenshots'
$pages = Join-Path $run 'pages'
New-Item -ItemType Directory -Force -Path $shots,$pages | Out-Null
$profile = Join-Path $env:TEMP ('TeaShopCapture_' + [Guid]::NewGuid().ToString('N'))
$groups = [ordered]@{
 '01-database'='A-inspect.txt'; '02-crud'='A-crud.txt'; '03-queries'='A-query.txt';
 '04-views'='A-view.txt'; '05-constraints'='A-constraint.txt'; '06-roles'='A-role.txt';
 '07-tests'='A-test.txt'; '08-services'='A-services.txt'; '09-cancellation'='A-cancellation.txt';
 '10-reproduction'='manifest.json'
}
$images = @()
foreach ($entry in $groups.GetEnumerator()) {
 $source = Join-Path $run $entry.Value
 $lines = [IO.File]::ReadAllLines($source,[Text.Encoding]::UTF8)
 for ($start=0; $start -lt $lines.Length; $start+=44) {
  $number = [int]($start/44)+1
  $last = [Math]::Min($start+43,$lines.Length-1)
  $content = [Net.WebUtility]::HtmlEncode(($lines[$start..$last] -join "`n"))
  $label = $entry.Key + '-' + $number.ToString('00')
  $htmlPath = Join-Path $pages ($label+'.html')
  $pngPath = Join-Path $shots ($label+'.png')
  $sha = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
  $html = @"
<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>TeaShop v0.1 | $label</title>
<style>*{box-sizing:border-box}body{margin:0;background:#fff;color:#142b35;padding:42px 48px;font-family:Arial,'Microsoft YaHei',sans-serif}
h1{font-size:28px;margin:0 0 14px}p{font-size:16px;color:#45616c;margin:8px 0}pre{font:13px/23px Consolas,'Microsoft YaHei',monospace;white-space:pre;margin-top:24px;padding:24px;background:#f4f7f8;border:1px solid #cbd7db}footer{font-size:13px;margin-top:16px;color:#45616c}</style>
<h1>TeaShop v0.1 / $label</h1><p>Verbatim SQL output | $($entry.Value) | lines $($start+1)-$($last+1)</p>
<p>Run: $($manifest.prefix) | SQL verification: $($manifest.status)</p><pre>$content</pre>
<footer>SHA-256: $sha<br>Actual browser screenshot of a local result page. This is not an SSMS screenshot.</footer></html>
"@
  [IO.File]::WriteAllText($htmlPath,$html,[Text.UTF8Encoding]::new($false))
  $uri = ([Uri]$htmlPath).AbsoluteUri
  $arguments = '--headless=new --disable-gpu --no-first-run --no-default-browser-check --hide-scrollbars --window-size=2200,1400 --user-data-dir="' + $profile + '" --screenshot="' + $pngPath + '" "' + $uri + '"'
  $process = Start-Process -FilePath $browser -ArgumentList $arguments -WindowStyle Hidden -PassThru
  if (-not $process.WaitForExit(60000)) { throw "Browser capture timed out: $label" }
  if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $pngPath)) { throw "Browser capture failed: $label" }
  $images += 'screenshots/'+$label+'.png'
 }
}
$index = @('# v0.1 execution results','','SQL verification: PASSED','',('Run: '+$manifest.prefix),'',
 'Screenshots below capture verbatim SQL logs in local browser pages. They are not simulated SSMS windows.', '')
foreach ($entry in $groups.GetEnumerator()) { $index += '- ['+$entry.Value+']('+$entry.Value+')' }
$index += ''
foreach ($img in $images) { $index += '!['+$img+']('+$img+')'; $index += '' }
$index | Set-Content -LiteralPath (Join-Path $run 'README.md') -Encoding UTF8
[ordered]@{sql='PASSED'; screenshots='CAPTURED'; count=$images.Count; run=$manifest.prefix; capturedAt=(Get-Date -Format o)} |
 ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'submission.json') -Encoding UTF8
Write-Host "Captured $($images.Count) real result-page screenshots."
