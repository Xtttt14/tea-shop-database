-- Record the requested locks while one of the two lab sessions is waiting.
SELECT r.session_id,r.blocking_session_id,r.wait_type,r.wait_time,r.wait_resource
FROM sys.dm_exec_requests r WHERE r.database_id=DB_ID() AND r.blocking_session_id<>0 ORDER BY r.session_id;
SELECT l.request_session_id,l.resource_type,RTRIM(l.resource_description) AS resource_description,l.request_mode,l.request_status,
 CASE WHEN l.resource_type='OBJECT' THEN OBJECT_NAME(l.resource_associated_entity_id,DB_ID())
 ELSE OBJECT_NAME(p.object_id,DB_ID()) END AS TableName
FROM sys.dm_tran_locks l LEFT JOIN sys.partitions p ON p.hobt_id=l.resource_associated_entity_id
WHERE l.resource_database_id=DB_ID() AND l.resource_type<>'DATABASE'
ORDER BY l.request_session_id,l.request_status,l.resource_type;
