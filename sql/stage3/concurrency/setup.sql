-- Dedicated test database only. Setup for the repeatable P/Q order and restock experiments.
IF DB_NAME() NOT LIKE 'TeaShopTest[_]%' THROW 57300,'Use a dedicated test database',1;
DECLARE @p int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @q int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @productP int=NEXT VALUE FOR app.SeqProduct;
DECLARE @productQ int=NEXT VALUE FOR app.SeqProduct;
INSERT dbo.Ingredient VALUES(@p,N'实验原料 P',N'份'),(@q,N'实验原料 Q',N'份');
INSERT dbo.Stock VALUES(@p,10,0),(@q,8,0);
INSERT dbo.Product VALUES(@productP,'LAB-P',N'实验商品 P',N'杯',12,0),(@productQ,'LAB-Q',N'实验商品 Q',N'杯',15,0);
INSERT dbo.Recipe VALUES(@productP,@p,1),(@productQ,@q,1);
INSERT app.IngredientPolicy VALUES(@p,N'并发实验',10),(@q,N'并发实验',8);
DECLARE @employee int=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeCode='E001');
INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note)
 SELECT NEXT VALUE FOR app.SeqStockMovement,IngredientID,'INBOUND',OnHand,@employee,N'P/Q 实验期初库存'
 FROM dbo.Stock WHERE IngredientID IN(@p,@q);
SELECT @p AS P,@q AS Q,@productP AS ProductP,@productQ AS ProductQ,@employee AS EmployeeID;
