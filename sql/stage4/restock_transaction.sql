-- v3.0. Only deploy to the dedicated course experiment.
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
IF DB_NAME() NOT LIKE 'TeaShopTest[_]W15[_]%' OR OBJECT_ID('app.restock_suggestion','U') IS NULL
 THROW 57700,'Run weeks 15 and 16 in the experiment database first',1;
IF OBJECT_ID('app.restock_attempt','U') IS NULL
BEGIN
 CREATE TABLE app.restock_attempt(
  AttemptID int IDENTITY PRIMARY KEY, BusinessDate date NOT NULL,
  RunID int NULL REFERENCES app.prediction_run, RestockID int NULL REFERENCES app.Restock,
  EmployeeID int NOT NULL, Status varchar(12) NOT NULL CHECK(Status IN('RECEIVED','NO_NEED','FAILED')),
  ExecutedAt datetime2(3) NOT NULL DEFAULT SYSDATETIME(), Reason nvarchar(1500) NOT NULL,
  CHECK((Status='RECEIVED' AND RestockID IS NOT NULL AND RunID IS NOT NULL)
     OR (Status='NO_NEED' AND RestockID IS NULL AND RunID IS NOT NULL)
     OR (Status='FAILED' AND RestockID IS NULL))
 );
END;
IF NOT EXISTS(SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('app.restock_attempt') AND name='UX_forecast_receipt')
 CREATE UNIQUE INDEX UX_forecast_receipt ON app.restock_attempt(BusinessDate) WHERE Status='RECEIVED';
IF NOT EXISTS(SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('app.restock_attempt') AND name='UX_forecast_run')
 CREATE UNIQUE INDEX UX_forecast_run ON app.restock_attempt(RunID) WHERE Status<>'FAILED';
IF OBJECT_ID('app.restock_feedback','U') IS NULL
BEGIN
 CREATE TABLE app.restock_feedback(
  AttemptID int REFERENCES app.restock_attempt, IngredientID int REFERENCES dbo.Ingredient,
  SuggestedQty decimal(18,3) NOT NULL, ActualQty decimal(12,3) NOT NULL,
  StockBefore decimal(12,3) NOT NULL, StockAfter decimal(12,3) NOT NULL,
  Reason nvarchar(200) NOT NULL, PRIMARY KEY(AttemptID,IngredientID),
  CHECK(ActualQty>=0 AND StockBefore+ActualQty=StockAfter)
 );
END;
GO
-- Course snapshot: reject incomplete batches, stale recipes and inconsistent totals.
CREATE OR ALTER VIEW app.ValidForecast AS
SELECT r.RunID,r.ForecastDate,r.FinishedAt
FROM app.prediction_run r
WHERE r.Status='SUCCESS' AND r.ForecastDate=DATEADD(day,1,r.TrainEnd)
 AND r.TrainEnd=(SELECT MAX(SalesDate) FROM app.SalesCalendar)
 AND r.TrainStart=(SELECT MIN(SalesDate) FROM app.SalesCalendar)
 AND (SELECT COUNT(*) FROM dbo.Product WHERE IsActive=1)=9
 AND (SELECT COUNT(*) FROM app.prediction_result WHERE RunID=r.RunID)=9
 AND NOT EXISTS (
   SELECT 1 FROM dbo.Product p LEFT JOIN app.prediction_result a
    ON a.ProductID=p.ProductID AND a.RunID=r.RunID
   WHERE p.IsActive=1 AND (a.ProductID IS NULL OR NOT EXISTS
    (SELECT 1 FROM dbo.Recipe c WHERE c.ProductID=p.ProductID)))
 AND NOT EXISTS (
   SELECT a.ProductID,c.IngredientID,c.Quantity,a.PlannedCups*c.Quantity
   FROM app.prediction_result a JOIN dbo.Recipe c ON c.ProductID=a.ProductID WHERE a.RunID=r.RunID
   EXCEPT SELECT ProductID,IngredientID,PerCup,RequiredQty FROM app.prediction_material WHERE RunID=r.RunID)
 AND (SELECT COUNT(*) FROM app.prediction_material WHERE RunID=r.RunID)=
     (SELECT COUNT(*) FROM dbo.Recipe c JOIN dbo.Product p ON p.ProductID=c.ProductID WHERE p.IsActive=1)
 AND (SELECT COUNT(*) FROM app.restock_suggestion WHERE RunID=r.RunID)=9
 AND NOT EXISTS (
   SELECT IngredientID,SUM(RequiredQty) FROM app.prediction_material WHERE RunID=r.RunID GROUP BY IngredientID
   EXCEPT SELECT IngredientID,Demand FROM app.restock_suggestion WHERE RunID=r.RunID)
 AND NOT EXISTS (
   SELECT IngredientID FROM app.restock_suggestion WHERE RunID=r.RunID
   EXCEPT SELECT IngredientID FROM app.prediction_material WHERE RunID=r.RunID);
GO
CREATE OR ALTER PROCEDURE app.ReceiveForecast
 @employee int, @businessDate date=NULL, @simulateFailure bit=0, @replay bit=0
AS
BEGIN
 SET NOCOUNT ON;
 SET XACT_ABORT ON;
 IF @@TRANCOUNT<>0 THROW 57701,'Use an autocommit connection for independent failure reporting',1;
 DECLARE @today date=CONVERT(date,SYSDATETIME()),@run int,@doc int,@attempt int,@lock int,
  @items nvarchar(max),@note nvarchar(200),@error nvarchar(1500);
 SET @businessDate=COALESCE(@businessDate,@today);
 DECLARE @lines TABLE(IngredientID int PRIMARY KEY, Qty decimal(18,3), BeforeQty decimal(12,3),
                      Reserved decimal(12,3), SnapshotQty decimal(12,3), SnapshotReserved decimal(12,3));
 DECLARE @draft TABLE(RestockID int,Status varchar(12));
 DECLARE @receipt TABLE(RestockID int,Status varchar(12),Changed bit);
 BEGIN TRY
  BEGIN TRAN;
  IF @businessDate<>@today AND NOT (COALESCE(@replay,0)=1 AND DB_NAME() LIKE 'TeaShopTest[_]W15[_]%'
      AND @businessDate='20261228')
    THROW 57702,'Forecast must match the business day',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Employee WITH(HOLDLOCK)
                WHERE EmployeeID=@employee AND IsActive=1 AND Job IN ('STOCK','MANAGER'))
    THROW 57703,'Active stock employee or manager required',1;
  EXEC @lock=sys.sp_getapplock @Resource='app.ReceiveForecast',@LockMode='Exclusive',
        @LockOwner='Transaction',@LockTimeout=10000;
  IF @lock<0 THROW 57704,'Cannot lock forecast receipt',1;
  SELECT @attempt=AttemptID FROM app.restock_attempt WHERE BusinessDate=@businessDate AND Status='RECEIVED';
  IF @attempt IS NULL
  BEGIN
   SELECT TOP(1) @run=RunID FROM app.ValidForecast WITH(HOLDLOCK)
   WHERE ForecastDate=@businessDate ORDER BY FinishedAt DESC,RunID DESC;
   IF @run IS NULL THROW 57705,'No complete successful forecast for this date',1;
   SELECT @attempt=AttemptID FROM app.restock_attempt WHERE RunID=@run AND Status='NO_NEED';
  END;
  IF @attempt IS NOT NULL
  BEGIN
   COMMIT;
   SELECT AttemptID,RunID,RestockID,Status,CAST(0 AS bit) Changed FROM app.restock_attempt WHERE AttemptID=@attempt;
   RETURN;
  END;

  INSERT @lines SELECT a.IngredientID,a.SuggestedQty,s.OnHand,s.Reserved,a.OnHand,a.Reserved
  FROM app.restock_suggestion a JOIN dbo.Stock s WITH(UPDLOCK,HOLDLOCK) ON s.IngredientID=a.IngredientID
  JOIN app.IngredientPolicy p WITH(HOLDLOCK) ON p.IngredientID=a.IngredientID
  WHERE a.RunID=@run AND a.SafetyStock=CEILING(p.Target*0.20);
  IF (SELECT COUNT(*) FROM @lines)<>9 OR EXISTS(SELECT 1 FROM @lines
    WHERE Qty<0 OR BeforeQty+Qty>999999999.999 OR BeforeQty<>SnapshotQty OR Reserved<>SnapshotReserved)
    THROW 57706,'Stock or policy changed, incomplete or invalid quantity. Regenerate forecast',1;
  IF EXISTS(SELECT 1 FROM @lines WHERE Qty>0)
  BEGIN
   SET @items=(SELECT IngredientID AS ingredient_id,Qty AS quantity FROM @lines WHERE Qty>0 ORDER BY IngredientID FOR JSON PATH);
   SET @note=CONCAT(N'预测运行 ',@run,N' / ',CONVERT(char(10),@businessDate,23));
   INSERT @draft EXEC app.CreateRestock @employee,@note,@items;
   SELECT @doc=RestockID FROM @draft;
   INSERT @receipt EXEC app.ReceiveRestock @doc,@employee,@simulateFailure;
   IF NOT EXISTS(SELECT 1 FROM @receipt WHERE RestockID=@doc AND Status='RECEIVED' AND Changed=1)
    THROW 57707,'Expected a new receipt',1;
  END;
  INSERT app.restock_attempt(BusinessDate,RunID,RestockID,EmployeeID,Status,Reason)
  VALUES(@businessDate,@run,@doc,@employee,IIF(@doc IS NULL,'NO_NEED','RECEIVED'),
         IIF(@doc IS NULL,N'全部库存充足',N'按预测建议入库'));
  SET @attempt=CONVERT(int,SCOPE_IDENTITY());
  INSERT app.restock_feedback(AttemptID,IngredientID,SuggestedQty,ActualQty,StockBefore,StockAfter,Reason)
  SELECT @attempt,l.IngredientID,l.Qty,COALESCE(d.Quantity,0),l.BeforeQty,s.OnHand,
         IIF(l.Qty=0,N'库存充足，未入库',N'按建议量入库')
  FROM @lines l JOIN dbo.Stock s ON s.IngredientID=l.IngredientID
  LEFT JOIN app.RestockLine d ON d.RestockID=@doc AND d.IngredientID=l.IngredientID;
  IF EXISTS(SELECT 1 FROM app.restock_feedback WHERE AttemptID=@attempt AND ActualQty<>SuggestedQty)
   THROW 57708,'Receipt differs from the approved quantities',1;
  COMMIT;
  SELECT AttemptID,RunID,RestockID,Status,CAST(IIF(RestockID IS NULL,0,1) AS bit) Changed
  FROM app.restock_attempt WHERE AttemptID=@attempt;
 END TRY
 BEGIN CATCH
  SET @error=LEFT(CONCAT(ERROR_NUMBER(),N' ',ERROR_MESSAGE()),1500);
  IF XACT_STATE()<>0 ROLLBACK;
  -- Table variables preserve the locked pre-write quantities across rollback.
  BEGIN TRAN;
  INSERT app.restock_attempt(BusinessDate,RunID,EmployeeID,Status,Reason)
   VALUES(@businessDate,@run,@employee,'FAILED',@error);
  SET @attempt=CONVERT(int,SCOPE_IDENTITY());
  INSERT app.restock_feedback(AttemptID,IngredientID,SuggestedQty,ActualQty,StockBefore,StockAfter,Reason)
   SELECT @attempt,IngredientID,Qty,0,BeforeQty,BeforeQty,N'事务回滚，实际入库为零' FROM @lines;
  COMMIT;
  THROW;
 END CATCH;
END;
GO
CREATE OR ALTER VIEW app.ForecastTrace AS
SELECT a.AttemptID,a.BusinessDate,a.RunID,a.RestockID,a.EmployeeID,a.Status,a.ExecutedAt,a.Reason AS AttemptReason,
 f.IngredientID,i.IngredientName,i.Unit,f.SuggestedQty,f.ActualQty,f.StockBefore,f.StockAfter,f.Reason
FROM app.restock_attempt a LEFT JOIN app.restock_feedback f ON a.AttemptID=f.AttemptID
LEFT JOIN dbo.Ingredient i ON f.IngredientID=i.IngredientID;
