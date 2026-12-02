-- Dedicated lab database only. Replay one marked step at a time.
-- STEP B1
SET DEADLOCK_PRIORITY LOW;
BEGIN TRAN;
UPDATE dbo.Stock WITH(ROWLOCK) SET OnHand=OnHand+7 WHERE IngredientID={q};
-- STEP B2
UPDATE dbo.Stock WITH(ROWLOCK) SET OnHand=OnHand+7 WHERE IngredientID={p};
