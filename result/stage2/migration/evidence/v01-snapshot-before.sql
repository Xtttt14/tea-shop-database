SET NOCOUNT ON;
-- Stable structure and data signature. System-assigned object IDs and names are excluded.
SELECT t.name AS TableName,c.column_id,c.name AS ColumnName,ty.name AS DataType,
 c.max_length,c.precision,c.scale,c.is_nullable,cc.definition AS ComputedDefinition,dc.definition AS DefaultDefinition
FROM sys.tables t JOIN sys.columns c ON t.object_id=c.object_id
JOIN sys.types ty ON c.user_type_id=ty.user_type_id
LEFT JOIN sys.computed_columns cc ON c.object_id=cc.object_id AND c.column_id=cc.column_id
LEFT JOIN sys.default_constraints dc ON c.default_object_id=dc.object_id
WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,c.column_id;
SELECT t.name AS TableName,k.definition FROM sys.check_constraints k JOIN sys.tables t ON k.parent_object_id=t.object_id
ORDER BY t.name,k.definition;
SELECT t.name AS TableName,i.type_desc,i.is_unique,i.is_primary_key,i.is_unique_constraint,i.filter_definition,
 ic.key_ordinal,c.name AS ColumnName
FROM sys.indexes i JOIN sys.tables t ON i.object_id=t.object_id
JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
WHERE i.index_id>0 ORDER BY t.name,i.is_primary_key DESC,i.is_unique_constraint DESC,c.name,ic.key_ordinal;
SELECT OBJECT_NAME(f.parent_object_id) AS ChildTable,pc.name AS ChildColumn,
 OBJECT_NAME(f.referenced_object_id) AS ParentTable,rc.name AS ParentColumn
FROM sys.foreign_key_columns f
JOIN sys.columns pc ON pc.object_id=f.parent_object_id AND pc.column_id=f.parent_column_id
JOIN sys.columns rc ON rc.object_id=f.referenced_object_id AND rc.column_id=f.referenced_column_id
ORDER BY ChildTable,ChildColumn,ParentTable,ParentColumn;
SELECT name,CONVERT(varchar(64),HASHBYTES('SHA2_256',OBJECT_DEFINITION(object_id)),2) AS DefinitionSHA256
FROM sys.views ORDER BY name;
SELECT USER_NAME(grantee_principal_id) AS Grantee,state_desc,permission_name,class_desc,
 CASE class WHEN 1 THEN OBJECT_NAME(major_id) WHEN 3 THEN SCHEMA_NAME(major_id) ELSE 'DATABASE' END AS ScopeName
FROM sys.database_permissions ORDER BY Grantee,class_desc,ScopeName,permission_name;
SELECT USER_NAME(role_principal_id) AS RoleName,USER_NAME(member_principal_id) AS MemberName
FROM sys.database_role_members ORDER BY RoleName,MemberName;
DECLARE @table sysname,@order nvarchar(max),@sql nvarchar(max),@json nvarchar(max);
DECLARE tables CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name;
OPEN tables; FETCH NEXT FROM tables INTO @table;
WHILE @@FETCH_STATUS=0
BEGIN
 SELECT @order=STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(c.name)),',') WITHIN GROUP(ORDER BY ic.key_ordinal)
 FROM sys.indexes i JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
 JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
 WHERE i.object_id=OBJECT_ID(N'dbo.'+QUOTENAME(@table)) AND i.is_primary_key=1;
 SET @sql=N'SELECT @j=(SELECT * FROM dbo.'+QUOTENAME(@table)+N' ORDER BY '+@order+N' FOR JSON PATH,INCLUDE_NULL_VALUES)';
 EXEC sys.sp_executesql @sql,N'@j nvarchar(max) OUTPUT',@j=@json OUTPUT;
 PRINT CONCAT('DATA ',@table,' ',CONVERT(varchar(64),HASHBYTES('SHA2_256',@json),2));
 FETCH NEXT FROM tables INTO @table;
END;
CLOSE tables; DEALLOCATE tables;
