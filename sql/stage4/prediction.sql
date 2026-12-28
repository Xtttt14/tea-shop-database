-- Additive installation in the Week 15 test database. Caller commits the DDL.
IF DB_NAME() NOT LIKE 'TeaShopTest[_]W15[_]%' OR OBJECT_ID('app.FeatureDataset','V') IS NULL
 THROW 57600,'Initialize the Week 15 experiment first',1;

IF OBJECT_ID('app.prediction_run','U') IS NULL
CREATE TABLE app.prediction_run(
 RunID int IDENTITY PRIMARY KEY,
 StartedAt datetime2(3) NOT NULL DEFAULT SYSDATETIME(), FinishedAt datetime2(3),
 ForecastDate date NOT NULL, TrainStart date NOT NULL, EvaluationTrainEnd date NOT NULL,
 TrainEnd date NOT NULL, DataVersion char(64), ModelName varchar(100) NOT NULL,
 FeatureSpec nvarchar(500) NOT NULL,
 Status varchar(10) NOT NULL DEFAULT 'RUNNING', ErrorMessage nvarchar(1500),
 CHECK(TrainStart<=EvaluationTrainEnd AND EvaluationTrainEnd<TrainEnd AND TrainEnd<ForecastDate),
 CHECK((Status='RUNNING' AND FinishedAt IS NULL AND ErrorMessage IS NULL)
    OR (Status='SUCCESS' AND FinishedAt IS NOT NULL AND ErrorMessage IS NULL AND DataVersion IS NOT NULL)
    OR (Status='FAILED' AND FinishedAt IS NOT NULL AND ErrorMessage IS NOT NULL))
);

IF OBJECT_ID('app.prediction_result','U') IS NULL
CREATE TABLE app.prediction_result(
 RunID int REFERENCES app.prediction_run, ProductID int REFERENCES dbo.Product,
 RawPrediction float NOT NULL, NonnegativePrediction float NOT NULL,
 PlannedCups int NOT NULL, TestMAE float NOT NULL, TestRMSE float NOT NULL,
 PRIMARY KEY(RunID,ProductID),
 CHECK(NonnegativePrediction=CASE WHEN RawPrediction<0 THEN 0 ELSE RawPrediction END
       AND PlannedCups=CEILING(NonnegativePrediction) AND TestMAE>=0 AND TestRMSE>=0)
);

IF OBJECT_ID('app.prediction_test','U') IS NULL
CREATE TABLE app.prediction_test(
 RunID int, ProductID int, SalesDate date, Actual int NOT NULL CHECK(Actual>=0),
 RawPrediction float NOT NULL, Predicted float NOT NULL CHECK(Predicted>=0),
 PRIMARY KEY(RunID,ProductID,SalesDate),
 FOREIGN KEY(RunID,ProductID) REFERENCES app.prediction_result
);

IF OBJECT_ID('app.prediction_material','U') IS NULL
CREATE TABLE app.prediction_material(
 RunID int, ProductID int, IngredientID int REFERENCES dbo.Ingredient,
 PerCup decimal(12,3) NOT NULL CHECK(PerCup>0), RequiredQty decimal(18,3) NOT NULL CHECK(RequiredQty>=0),
 PRIMARY KEY(RunID,ProductID,IngredientID),
 FOREIGN KEY(RunID,ProductID) REFERENCES app.prediction_result
);

IF OBJECT_ID('app.restock_suggestion','U') IS NULL
CREATE TABLE app.restock_suggestion(
 RunID int REFERENCES app.prediction_run, IngredientID int REFERENCES dbo.Ingredient,
 Demand decimal(18,3) NOT NULL, OnHand decimal(12,3) NOT NULL, Reserved decimal(12,3) NOT NULL,
 SafetyStock decimal(12,3) NOT NULL, SuggestedQty decimal(18,3) NOT NULL,
 PRIMARY KEY(RunID,IngredientID),
 CHECK(Demand>=0 AND SafetyStock>=0 AND OnHand>=Reserved AND Reserved>=0),
 CHECK(SuggestedQty=CASE WHEN Demand+SafetyStock>OnHand-Reserved
   THEN CEILING(Demand+SafetyStock-OnHand+Reserved) ELSE 0 END)
);
