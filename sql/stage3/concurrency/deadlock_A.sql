-- Dedicated lab database only. Replay one marked step at a time.
-- STEP A1
SET DEADLOCK_PRIORITY NORMAL;
BEGIN TRAN;
UPDATE dbo.Stock WITH(ROWLOCK) SET OnHand=OnHand+1 WHERE IngredientID={p};
-- STEP A2
UPDATE dbo.Stock WITH(ROWLOCK) SET OnHand=OnHand+1 WHERE IngredientID={q};
-- STEP A3
COMMIT;
