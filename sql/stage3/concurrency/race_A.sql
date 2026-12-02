-- Dedicated lab database only. Replay one marked step at a time.
-- STEP A1
EXEC app.CompleteOrder {order},{employee},0,1;
