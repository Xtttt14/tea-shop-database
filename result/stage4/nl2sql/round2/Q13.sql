WITH Ranked AS (
    SELECT o.MemberID, o.OrderID,
           ROW_NUMBER() OVER (PARTITION BY o.MemberID ORDER BY o.CompletedAt DESC, o.OrderID DESC) AS rn
    FROM dbo.SalesOrder AS o
    WHERE o.Status = 'COMPLETED'
      AND o.MemberID IS NOT NULL
      AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
      AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
)
SELECT MemberID, OrderID
FROM Ranked
WHERE rn = 1
ORDER BY MemberID ASC;