SELECT Channel, CAST(ROUND(AVG(Payable), 2) AS decimal(18,2)) AS AverageOrderValue
FROM dbo.SalesOrder
WHERE Status = 'COMPLETED'
  AND CompletedAt >= CAST('2026-09-09' AS datetime2(0))
  AND CompletedAt < CAST('2026-09-11' AS datetime2(0))
GROUP BY Channel
ORDER BY Channel ASC;