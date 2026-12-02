-- Dedicated lab database only. Replay one marked step at a time.
-- STEP A1
BEGIN TRAN;
EXEC app.CompleteOrder {order},{employee},0,1;
-- STEP A2
COMMIT;
