param(
 [string]$Server = '.\SQLEXPRESS',
 [string]$DatabasePrefix = ('TeaShopVerify_' + (Get-Date -Format 'yyyyMMdd_HHmmss')),
 [switch]$FinalizeSubmission
)
$ErrorActionPreference = 'Stop'
if ($DatabasePrefix -notmatch '^TeaShopVerify_[A-Za-z0-9_]{1,75}$') { throw 'Use a TeaShopVerify_ prefix and only ASCII letters, digits and underscores.' }
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$out = Join-Path $root ('result/generated/stage1/' + $DatabasePrefix)
if (Test-Path -LiteralPath $out) { throw 'Evidence directory exists. Choose a new prefix; existing evidence will not be overwritten.' }
New-Item -ItemType Directory -Path $out -Force | Out-Null
$sqlcmd = (Get-Command sqlcmd -ErrorAction Stop).Source
$baseArgs = @('-S',$Server,'-E','-C','-b','-r','1','-f','65001')
$scripts = @('00-create.sql','01-schema.sql','constraint.sql','02-seed.sql','view.sql','role.sql')
$demos = @('week2-samples.sql','crud.sql','services.sql','cancellation.sql','query.sql','test.sql')
$manifest = [ordered]@{ startedAt=(Get-Date -Format o); server=$Server; prefix=$DatabasePrefix; status='RUNNING'; files=@{} }
foreach ($name in ($scripts + $demos + @('snapshot.sql','inspect.sql'))) {
 $manifest.files[$name] = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $root ('sql/' + $name))).Hash
}
function Invoke-CourseSql([string]$Database,[string]$Name,[string]$Label) {
 $source = Join-Path $root ('sql/' + $Name)
 $temp = Join-Path $out ($Label + '.sql')
 # Existing scripts stay unchanged; only the exact course database identifier is substituted.
 $content = [IO.File]::ReadAllText($source).Replace('TeaShopCourse',$Database)
 [IO.File]::WriteAllText($temp,$content,[Text.UTF8Encoding]::new($false))
 $log = Join-Path $out ($Label + '.txt')
 $formatArgs = if ($Name -eq 'week2-samples.sql') { @('-w','65535','-W','-s','|') } else { @('-w','240','-y','80') }
 & $sqlcmd @baseArgs @formatArgs -d $(if ($Name -eq '00-create.sql') {'master'} else {$Database}) -i $temp -o $log
 if ($LASTEXITCODE -ne 0) { throw "SQL failed: $Name (exit $LASTEXITCODE), see $log and console error." }
 Write-Host "PASS $Database $Name"
}
try {
 foreach ($suffix in @('A','B')) {
  $database = $DatabasePrefix + '_' + $suffix
  # Refuse to touch an existing database. No DROP DATABASE appears in this runner.
  & $sqlcmd @baseArgs -d master -Q "IF DB_ID(N'$database') IS NOT NULL THROW 51400,'Verification database already exists',1;"
  if ($LASTEXITCODE -ne 0) { throw 'Connection failed or verification database exists.' }
  foreach ($name in $scripts) { Invoke-CourseSql $database $name ($suffix + '-' + $name.Replace('.sql','')) }
  Invoke-CourseSql $database 'inspect.sql' ($suffix + '-inspect')
  Invoke-CourseSql $database 'snapshot.sql' ($suffix + '-before')
  foreach ($name in $demos) { Invoke-CourseSql $database $name ($suffix + '-' + $name.Replace('.sql','')) }
  Invoke-CourseSql $database 'snapshot.sql' ($suffix + '-after')
  if ((Get-FileHash (Join-Path $out ($suffix+'-before.txt'))).Hash -ne (Get-FileHash (Join-Path $out ($suffix+'-after.txt'))).Hash) {
   throw "Demonstrations changed persistent data or structure in database $database"
  }
 }
 if ((Get-FileHash (Join-Path $out 'A-before.txt')).Hash -ne (Get-FileHash (Join-Path $out 'B-before.txt')).Hash) { throw 'Fresh database reproducibility mismatch.' }
 $manifest.status='PASSED'
 $manifest.result='Two fresh databases match; all SQL exit codes zero; demonstrations leave schema and seed data unchanged.'
 Write-Host $manifest.result
} catch {
 $manifest.status='FAILED'; $manifest.error=$_.Exception.Message
 throw
} finally {
 $manifest.finishedAt=(Get-Date -Format o)
 $manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $out 'manifest.json') -Encoding UTF8
}

if ($FinalizeSubmission) {
 & (Join-Path $PSScriptRoot 'export-results.ps1') -RunDirectory $out
 Write-Host 'Submission ready: SQL verified and result screenshots captured.'
}
