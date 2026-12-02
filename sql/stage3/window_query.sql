-- Ranking operates on completed sales over the selected inclusive interval.
DECLARE @start date='2026-09-01',@finish date='2026-09-30';
SELECT ProductID,ProductName,SalesQuantity,SalesAmount,
 DENSE_RANK() OVER(ORDER BY SalesQuantity DESC) AS SalesRank
FROM app.ProductSalesSummary(@start,@finish) ORDER BY SalesRank,ProductID;
-- Including zero-sale dates makes ROWS 2 PRECEDING a three-calendar-day window.
;WITH dates AS (
 SELECT @start AS SalesDate
 UNION ALL SELECT DATEADD(day,1,SalesDate) FROM dates WHERE SalesDate<@finish
), totals AS (
 SELECT d.SalesDate,COALESCE(s.ReceiptTotal,0) AS Revenue
 FROM dates d LEFT JOIN dbo.v_DailySales s ON s.SalesDate=d.SalesDate
)
SELECT SalesDate,Revenue,SUM(Revenue) OVER(ORDER BY SalesDate ROWS UNBOUNDED PRECEDING) AS RunningRevenue,
 AVG(Revenue) OVER(ORDER BY SalesDate ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS ThreeDayAverage
FROM totals ORDER BY SalesDate OPTION(MAXRECURSION 366);
