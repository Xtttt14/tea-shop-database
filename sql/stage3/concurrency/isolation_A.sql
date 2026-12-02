-- Dedicated lab database only. Replay one marked step at a time.
-- STEP A1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRAN;
EXEC app.ReceiveRestock {doc},{employee};
-- STEP A2
ROLLBACK;
