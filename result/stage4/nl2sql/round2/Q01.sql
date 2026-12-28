SELECT ProductID, ProductName, CupSize, Price
FROM dbo.Product
WHERE IsActive = 1 AND Price >= 16
ORDER BY Price DESC, ProductID ASC;