SET NOCOUNT ON;
DECLARE @data nvarchar(4000)=CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'));
DECLARE @logs nvarchar(4000)=CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultLogPath'));
IF @data IS NULL OR @logs IS NULL THROW 56201,'Missing SQL Server default paths',1;
DECLARE @backup nvarchar(4000)=@data+N'TeaShopWeek6_20261014_Aligned.bak';
BACKUP DATABASE [TeaShopWeek6_20261014_Aligned_v01] TO DISK=@backup WITH COPY_ONLY,CHECKSUM;
RESTORE VERIFYONLY FROM DISK=@backup WITH CHECKSUM;
DECLARE @d nvarchar(4000)=@data+N'TeaShopWeek6_20261014_Aligned_v10.mdf',@l nvarchar(4000)=@logs+N'TeaShopWeek6_20261014_Aligned_v10.ldf';
RESTORE DATABASE [TeaShopWeek6_20261014_Aligned_v10] FROM DISK=@backup WITH CHECKSUM,
 MOVE N'TeaShopWeek6_20261014_Aligned_v01' TO @d,MOVE N'TeaShopWeek6_20261014_Aligned_v01_log' TO @l;
SELECT @backup AS BackupPath;