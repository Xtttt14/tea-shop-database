param(
 [string]$Server='.\SQLEXPRESS',
 [string]$Prefix=('TeaShopWeek6_'+(Get-Date -Format 'yyyyMMdd_HHmmss')),
 [switch]$ExportBackup
)
$ErrorActionPreference='Stop'
if($Prefix -notmatch '^TeaShopWeek6_[A-Za-z0-9_]{1,60}$'){throw 'Invalid isolated database prefix'}
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$out=Join-Path $root ('result/generated/migration/'+$Prefix)
if(Test-Path -LiteralPath $out){throw 'Evidence directory already exists'}
New-Item -ItemType Directory -Path $out | Out-Null
$source=$Prefix+'_v01'; $target=$Prefix+'_v10'
$exe=(Get-Command sqlcmd -ErrorAction Stop).Source
$argsSql=@('-S',$Server,'-E','-C','-b','-r','1','-f','65001','-w','65535','-y','0','-l','10')
$manifest=[ordered]@{status='RUNNING';startedAt=(Get-Date -Format o);server=$Server;baseline=$source;target=$target;files=@{}}
function Run-Sql([string]$Database,[string]$Label,[string]$Content,[switch]$ExpectedFailure,[int]$ExpectedError=0){
 $path=Join-Path $out ($Label+'.sql'); $log=Join-Path $out ($Label+'.txt')
 [IO.File]::WriteAllText($path,$Content,[Text.UTF8Encoding]::new($false))
 & $exe @argsSql -d $Database -i $path -o $log
 $exitCode=$LASTEXITCODE
 if($ExpectedFailure){
  if($exitCode -eq 0){throw "Expected rejection succeeded: $Label"}
  if($ExpectedError -and ([IO.File]::ReadAllText($log) -notmatch "\b$ExpectedError\b")){throw "Wrong rejection code: $Label; expected $ExpectedError"}
 }
 elseif($exitCode -ne 0){throw "SQL failed: $Label; see $log"}
 Write-Host "PASS $Label"
}
function Run-File([string]$Database,[string]$Name,[string]$Label){
 $path=Join-Path $root ('sql/'+$Name)
 $manifest.files[$Name]=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
 $replacement=if($Name -eq '00-create.sql'){$source}else{$Database}
 Run-Sql $Database $Label ([IO.File]::ReadAllText($path).Replace('TeaShopCourse',$replacement))
}
try{
 Run-Sql master '00-preflight' "IF DB_ID(N'$source') IS NOT NULL OR DB_ID(N'$target') IS NOT NULL THROW 56200,'Database already exists',1;"
 foreach($name in @('00-create.sql','01-schema.sql','constraint.sql','02-seed.sql','view.sql','role.sql','test.sql')){
  Run-File $(if($name -eq '00-create.sql'){'master'}else{$source}) $name ('v01-'+$name.Replace('.sql',''))
 }
 Run-File $source 'snapshot.sql' 'v01-snapshot-before'
 Run-File $source 'week5-audit.sql' 'v01-week5-audit'
 # Freeze the exact rebuilt week-five checklist used for this run.
 $manifest.week5Files=@{}
 foreach($relative in @('docs/stage2/design/entities.md','docs/stage2/design/relationships.md','docs/stage2/design/rules.md','docs/stage2/design/issues.md','docs/stage2/design/coverage.json')){
  $manifest.week5Files[$relative]=(Get-FileHash -LiteralPath (Join-Path $root $relative) -Algorithm SHA256).Hash
 }
 # SQL Server writes the COPY_ONLY backup in its own default data directory.
 # Restore uses new physical files and never WITH REPLACE.
 $backupSql=@"
SET NOCOUNT ON;
DECLARE @data nvarchar(4000)=CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'));
DECLARE @logs nvarchar(4000)=CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultLogPath'));
IF @data IS NULL OR @logs IS NULL THROW 56201,'Missing SQL Server default paths',1;
DECLARE @backup nvarchar(4000)=@data+N'$Prefix.bak';
BACKUP DATABASE [$source] TO DISK=@backup WITH COPY_ONLY,CHECKSUM;
RESTORE VERIFYONLY FROM DISK=@backup WITH CHECKSUM;
DECLARE @d nvarchar(4000)=@data+N'$target.mdf',@l nvarchar(4000)=@logs+N'$target.ldf';
RESTORE DATABASE [$target] FROM DISK=@backup WITH CHECKSUM,
 MOVE N'$source' TO @d,MOVE N'${source}_log' TO @l;
SELECT @backup AS BackupPath;
"@
 Run-Sql master '01-backup-restore' $backupSql
 Run-File $target 'snapshot.sql' 'copy-snapshot'
 if((Get-FileHash (Join-Path $out 'v01-snapshot-before.txt')).Hash -ne (Get-FileHash (Join-Path $out 'copy-snapshot.txt')).Hash){throw 'Restored copy differs from baseline'}
 $manifest.backupFile=$Prefix+'.bak'
 $manifest.backupExport='ServerOnly'
 $backupEvidence='- Verified backup retained on the SQL Server host: '+$manifest.backupFile
 if($ExportBackup){
  $backupPath=(& $exe -S $Server -E -C -b -h -1 -W -Q "SET NOCOUNT ON; SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'))+N'$Prefix.bak';" | Out-String).Trim()
  if($LASTEXITCODE -ne 0){throw 'Cannot locate verified backup'}
  $exportPath=Join-Path $out 'v01-copy-only.bak'
  Copy-Item -LiteralPath $backupPath -Destination $exportPath
  $manifest.backupSHA256=(Get-FileHash -LiteralPath $exportPath).Hash
  $manifest.backupExport='Copied'
  $backupEvidence='- [Baseline database backup](v01-copy-only.bak)'
 }
 Run-File $target 'week6-baseline.sql' '02-baseline'
 # Test rejection of conflicting ownership without modifying the baseline DB.
 Run-Sql $target '03-conflict-inject' "UPDATE dbo.PointExchange SET MemberID=CASE WHEN MemberID=1 THEN 2 ELSE 1 END;"
 $migration=[IO.File]::ReadAllText((Join-Path $root 'sql/migration.sql'))
 Run-Sql $target '04-conflict-rejected' $migration -ExpectedFailure -ExpectedError 56013
 Run-Sql $target '05-conflict-restore' "IF OBJECT_ID('dbo.PointExchangeEvent') IS NOT NULL THROW 56202,'Conflict failure left new table',1; UPDATE e SET MemberID=c.MemberID FROM dbo.PointExchange e JOIN dbo.MemberCoupon c ON c.MemberCouponID=e.MemberCouponID;"
 # I12: a database with disabled/untrusted CHECK is not the week-five baseline.
 Run-Sql $target '05a-baseline-drift-inject' "ALTER TABLE dbo.Product NOCHECK CONSTRAINT CK_Product_Price;"
 Run-Sql $target '05b-baseline-drift-rejected' $migration -ExpectedFailure -ExpectedError 56020
 Run-Sql $target '05c-baseline-drift-restore' "IF OBJECT_ID('dbo.PointExchangeEvent') IS NOT NULL THROW 56205,'Baseline rejection left a new table',1; ALTER TABLE dbo.Product WITH CHECK CHECK CONSTRAINT CK_Product_Price;"
 # Force a failure after new table creation / FK adjustment to test transactional DDL rollback.
 Run-Sql $target '06-rollback-inject' "EXEC(N'CREATE SCHEMA archive AUTHORIZATION dbo');"
 Run-Sql $target '07-rollback-rejected' $migration -ExpectedFailure -ExpectedError 56015
 Run-Sql $target '08-rollback-check' "IF OBJECT_ID('dbo.PointExchange','U') IS NULL OR OBJECT_ID('dbo.PointExchangeEvent') IS NOT NULL THROW 56203,'DDL rollback failed',1; IF NOT EXISTS(SELECT 1 FROM sys.foreign_keys WHERE parent_object_id=OBJECT_ID('dbo.PointLedger') AND referenced_object_id=OBJECT_ID('dbo.PointExchange')) THROW 56204,'FK rollback failed',1; DROP SCHEMA archive; PRINT 'PASS: original table and FK restored after mid-migration failure';"
 Run-File $target 'migration.sql' '09-migration'
 Run-File $target 'snapshot.sql' 'v10-before-regression'
 Run-File $target 'regression.sql' '10-regression'
 Run-File $target 'snapshot.sql' 'v10-after-regression'
 if((Get-FileHash (Join-Path $out 'v10-before-regression.txt')).Hash -ne (Get-FileHash (Join-Path $out 'v10-after-regression.txt')).Hash){throw 'Regression changed persistent business state'}
 Run-Sql $target '11-repeat-rejected' $migration -ExpectedFailure -ExpectedError 56011
 Run-File $source 'snapshot.sql' 'v01-snapshot-after'
 if((Get-FileHash (Join-Path $out 'v01-snapshot-before.txt')).Hash -ne (Get-FileHash (Join-Path $out 'v01-snapshot-after.txt')).Hash){throw 'Baseline DB changed'}
 $manifest.status='PASSED'
 $manifest.result='Verified backup/restore; baseline unchanged; ownership conflict and mid-DDL failures rejected; successful migration; regression rolled back all test writes; repeat migration rejected.'
}catch{
 $manifest.status='FAILED';$manifest.error=$_.Exception.Message;throw
}finally{
 $manifest.finishedAt=(Get-Date -Format o)
 $manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $out 'manifest.json') -Encoding utf8
}
Write-Host "Week 6 evidence: $out"
@(
 '# Week 6 execution evidence',
 '',
 'Status: PASSED. Original baseline preserved; migration performed on a restored copy.',
 '',
 '- [Manifest and SQL hashes](manifest.json)',
 '- [Backup and restore log](01-backup-restore.txt)',
 $backupEvidence,
 '- [Before migration results](02-baseline.txt)',
 '- [Migration output](09-migration.txt)',
 '- [Expected and actual regression results](10-regression.txt)',
 '- [Mid-migration rollback verification](08-rollback-check.txt)',
 '- [Repeated migration rejected](11-repeat-rejected.txt)'
) | Set-Content -LiteralPath (Join-Path $out 'README.md') -Encoding utf8
