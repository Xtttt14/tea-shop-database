-- Dedicated lab database only. Replay one marked step at a time.
-- STEP A1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRAN;
SELECT OnHand FROM dbo.Stock WHERE IngredientID={p};
-- STEP A2
SELECT OnHand FROM dbo.Stock WHERE IngredientID={p};
-- STEP A3
COMMIT;
-- STEP A4
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRAN;
SELECT OnHand FROM dbo.Stock WHERE IngredientID={p};
