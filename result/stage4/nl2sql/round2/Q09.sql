SELECT m.MemberID, COUNT(o.OrderID) AS CompletedOrderCount, COALESCE(SUM(o.Payable), 0) AS TotalSpend
FROM dbo.Member AS m
LEFT JOIN dbo.SalesOrder AS o
    ON o.MemberID = m.MemberID
    AND o.Status = 'COMPLETED'
    AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
    AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
GROUP BY m.MemberID
ORDER BY m.MemberID ASC;