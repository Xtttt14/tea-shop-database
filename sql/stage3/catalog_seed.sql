-- Catalog additions. Business IDs come from existing sequences.
INSERT dbo.ProductCategory VALUES(1,NULL,N'茶饮');
INSERT dbo.ProductCategory VALUES(2,1,N'奶茶系列'),(3,1,N'纯茶系列'),(4,1,N'果茶系列');
INSERT dbo.ProductCategory VALUES(5,4,N'鲜果茶');
INSERT app.ProductClassification SELECT ProductID,2 FROM dbo.Product WHERE ProductCode IN('TEA-M','TEA-L','MILK-M');
INSERT app.IngredientPolicy SELECT IngredientID,
 CASE IngredientName WHEN N'杯具' THEN N'包装耗材' WHEN N'牛奶' THEN N'乳品' ELSE N'茶底' END,
 CASE WHEN Unit=N'套' THEN 1200 ELSE 12000 END
 FROM dbo.Ingredient;
DECLARE @jasmine int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @oolong int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @lemon int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @peach int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @pearls int=NEXT VALUE FOR app.SeqIngredient;
DECLARE @syrup int=NEXT VALUE FOR app.SeqIngredient;
INSERT dbo.Ingredient VALUES(@jasmine,N'茉莉茶汤',N'毫升'),(@oolong,N'乌龙茶汤',N'毫升'),
 (@lemon,N'鲜柠檬',N'克'),(@peach,N'白桃果肉',N'克'),(@pearls,N'黑糖珍珠',N'克'),(@syrup,N'黑糖浆',N'毫升');
INSERT app.IngredientPolicy VALUES(@jasmine,N'茶底',9000),(@oolong,N'茶底',9000),
 (@lemon,N'鲜果',3000),(@peach,N'鲜果',4000),(@pearls,N'小料',3000),(@syrup,N'糖浆',2500);
INSERT dbo.Stock(IngredientID,OnHand) SELECT IngredientID,Target FROM app.IngredientPolicy WHERE IngredientID IN(@jasmine,@oolong,@lemon,@peach,@pearls,@syrup);
INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note)
 SELECT NEXT VALUE FOR app.SeqStockMovement,s.IngredientID,'INBOUND',s.OnHand,
 (SELECT EmployeeID FROM dbo.Employee WHERE EmployeeCode='E001'),N'第三阶段菜单原料期初入库'
 FROM dbo.Stock s WHERE s.IngredientID IN(@jasmine,@oolong,@lemon,@peach,@pearls,@syrup);
DECLARE @j int=NEXT VALUE FOR app.SeqProduct;
DECLARE @o int=NEXT VALUE FOR app.SeqProduct;
DECLARE @l int=NEXT VALUE FOR app.SeqProduct;
DECLARE @p int=NEXT VALUE FOR app.SeqProduct;
DECLARE @b int=NEXT VALUE FOR app.SeqProduct;
DECLARE @m int=NEXT VALUE FOR app.SeqProduct;
INSERT dbo.Product VALUES(@j,'JASMINE-M',N'茉莉清茶',N'中杯',10,1),(@o,'OOLONG-L',N'炭焙乌龙',N'大杯',13,1),
 (@l,'LEMON-L',N'茉莉柠檬茶',N'大杯',17,1),(@p,'PEACH-M',N'白桃乌龙果茶',N'中杯',19,1),
 (@b,'PEARL-M',N'黑糖珍珠奶茶',N'中杯',16,1),(@m,'OOLONG-MILK-L',N'乌龙鲜奶茶',N'大杯',20,1);
INSERT app.ProductClassification VALUES(@j,3),(@o,3),(@l,5),(@p,5),(@b,2),(@m,2);
DECLARE @cup int=(SELECT IngredientID FROM dbo.Ingredient WHERE IngredientName=N'杯具'),
 @tea int=(SELECT IngredientID FROM dbo.Ingredient WHERE IngredientName=N'茶汤'),
 @milk int=(SELECT IngredientID FROM dbo.Ingredient WHERE IngredientName=N'牛奶');
INSERT dbo.Recipe VALUES(@j,@jasmine,300),(@j,@cup,1),(@o,@oolong,420),(@o,@cup,1),
 (@l,@jasmine,320),(@l,@lemon,45),(@l,@cup,1),(@p,@oolong,260),(@p,@peach,75),(@p,@cup,1),
 (@b,@tea,180),(@b,@milk,100),(@b,@pearls,55),(@b,@syrup,20),(@b,@cup,1),
 (@m,@oolong,280),(@m,@milk,140),(@m,@cup,1);
