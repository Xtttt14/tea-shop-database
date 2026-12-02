-- Dedicated lab database only. Replay one marked step at a time.
-- STEP B1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
EXEC app.ReceiveRestock {doc},{employee};
