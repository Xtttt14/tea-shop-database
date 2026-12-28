-- 只在临时查询测试库中运行。固定查询样本，不模拟支付与库存流水。
INSERT dbo.Product VALUES (4,'NEW-M',N'清茶',N'中杯',16,1),(5,'OLD-M',N'旧款',N'中杯',22,0);
INSERT dbo.Recipe VALUES (4,1,300),(4,3,1);
UPDATE dbo.Stock SET Reserved=300 WHERE IngredientID=1;
INSERT dbo.Member VALUES (3,'M003',N'测试会员丙','TEST-PHONE-003',0,24);

-- 9 日订单 7、8 同时完成，商品 1、2 各售 7 杯。10 日无完成单，退款不计入销售。
-- 订单 9 跨日，12、13 分别在 11 日最后一秒和 12 日零点完成。
INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,EmployeeID,Channel,Fulfillment,Status,CreatedAt,CompletedAt,GoodsAmount) VALUES
 (7,'W14-7',1,2,'ONLINE','PICKUP','COMPLETED','20260909 23:50','20260909 23:59:59',78),
 (8,'W14-8',1,2,'COUNTER','PICKUP','COMPLETED','20260909 23:40','20260909 23:59:59',96),
 (9,'W14-9',2,2,'ONLINE','PICKUP','COMPLETED','20260910 23:55','20260911',16),
 (10,'W14-10',3,2,'ONLINE','PICKUP','CANCELLED','20260910',NULL,160),
 (11,'W14-11',3,2,'ONLINE','PICKUP','REFUNDED','20260910','20260910 11:30',32),
 (12,'W14-12',2,2,'ONLINE','PICKUP','COMPLETED','20260911 23:50','20260911 23:59:59',24),
 (13,'W14-13',1,2,'COUNTER','PICKUP','COMPLETED','20260911 23:55','20260912',16);
INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,IsGift,Sugar,Temperature)
SELECT t.oid,t.line,p.ProductID,p.ProductName,p.CupSize,t.cups,IIF(t.gift=1,0,p.Price),t.gift,N'半糖',N'常温'
FROM (VALUES (7,1,1,2,0),(7,2,1,1,1),(7,3,3,3,0),(8,1,2,6,0),
 (9,1,4,1,0),(10,1,4,10,0),(11,1,4,2,0),(12,1,1,2,0),(13,1,2,1,0)) t(oid,line,pid,cups,gift)
JOIN dbo.Product p ON p.ProductID=t.pid;
