"""Week 17 acceptance. Run on an unreceived Week 16 experiment snapshot."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import re
import sys
from threading import Barrier

import pyodbc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset"))
from generate_history import DEFAULT_DB, SQL, configure, base_connection, OPTIONS  # noqa: E402
from export_dataset import require, rows, write_csv  # noqa: E402

DAY = date(2026, 12, 28)


def connect(name):
    db = pyodbc.connect(base_connection(name), autocommit=True, timeout=8)
    db.timeout = 30
    db.execute(OPTIONS).close()
    return db


def call(db, day=DAY, employee=4, simulate=False, replay=False):
    cur = db.execute(
        "EXEC app.ReceiveForecast ?,?,?,?", employee, day, int(simulate), int(replay)
    )
    result = None
    while True:
        if cur.description:
            result = dict(zip([c[0] for c in cur.description], cur.fetchone()))
        if not cur.nextset():
            break
    return result


def snapshot(db):
    return {
        table: db.execute("SELECT COUNT(*) FROM " + table).fetchval()
        for table in (
            "app.Restock",
            "app.RestockLine",
            "dbo.StockMovement",
            "app.StockAudit",
        )
    } | {
        "stock": [
            tuple(r)
            for r in db.execute(
                "SELECT IngredientID,OnHand,Reserved FROM dbo.Stock ORDER BY IngredientID"
            )
        ]
    }


def verify(name, folder, replay):
    configure(name)
    with closing(connect(name)) as db:
        for batch in re.split(
            r"^GO\s*$",
            (SQL / "restock_transaction.sql").read_text(encoding="utf-8"),
            flags=re.M,
        ):
            if batch.strip():
                db.execute(batch).close()
        require(
            replay
            or db.execute("SELECT CAST(SYSDATETIME() AS date)").fetchval() == DAY,
            "Use --replay for the historical course snapshot",
        )
        require(
            not db.execute(
                "SELECT COUNT(*) FROM app.restock_attempt WHERE Status='RECEIVED'"
            ).fetchval(),
            "Already received. Use a fresh experiment for full acceptance.",
        )
        valid = [
            r[0]
            for r in db.execute(
                "SELECT RunID FROM app.ValidForecast WHERE ForecastDate=? ORDER BY FinishedAt DESC,RunID DESC",
                DAY,
            )
        ]
        require(valid, "Missing complete forecast")
        rid = valid[0]
        before = snapshot(db)
        # Add an incomplete header only in an isolated transaction, then undo it.
        db.execute("BEGIN TRAN").close()
        try:
            incomplete = db.execute(
                """INSERT app.prediction_run(FinishedAt,ForecastDate,TrainStart,EvaluationTrainEnd,
             TrainEnd,DataVersion,ModelName,FeatureSpec,Status) OUTPUT inserted.RunID
             SELECT SYSDATETIME(),ForecastDate,TrainStart,EvaluationTrainEnd,TrainEnd,DataVersion,
             ModelName,FeatureSpec,Status FROM app.prediction_run WHERE RunID=?""",
                rid,
            ).fetchval()
            require(
                db.execute(
                    "SELECT COUNT(*) FROM app.ValidForecast WHERE RunID=?", incomplete
                ).fetchval()
                == 0,
                "Accepted incomplete forecast",
            )
        finally:
            db.execute("ROLLBACK").close()

        rejected = []
        for code, args in [
            (57702, dict(day=DAY - timedelta(days=1))),
            (57703, dict(employee=2)),
            (57309, dict(simulate=True)),
        ]:
            try:
                call(db, replay=replay, **args)
            except pyodbc.Error as exc:
                if str(code) not in str(exc):
                    raise
            else:
                raise AssertionError("Expected rejection " + str(code))
            require(before == snapshot(db), "Failed attempt changed business data")
            failure = db.execute(
                "SELECT TOP(1) AttemptID,Status,Reason FROM app.restock_attempt ORDER BY AttemptID DESC"
            ).fetchone()
            require(
                failure.Status == "FAILED" and failure.Reason.startswith(str(code)),
                "Missing failure feedback",
            )
            rejected.append(
                {"attempt": failure.AttemptID, "code": code, "unchanged": True}
            )
        require(
            db.execute(
                """SELECT COUNT(*) FROM app.restock_feedback WHERE AttemptID=?
                  AND StockBefore=StockAfter AND ActualQty=0""",
                failure.AttemptID,
            ).fetchval()
            == 9,
            "Missing rollback lines",
        )
        print(
            "PASS rejected dates, unauthorized job, incomplete forecast and receipt rollback",
            flush=True,
        )
        gate = Barrier(2, timeout=12)

        def receive(_):
            with closing(connect(name)) as other:
                gate.wait()
                return call(other, replay=replay)

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(receive, range(2)))
        doc = replies[0]["RestockID"]
        require(
            doc
            and all(
                r["RunID"] == rid
                and r["RestockID"] == doc
                and r["Status"] == "RECEIVED"
                for r in replies
            )
            and sum(r["Changed"] for r in replies) == 1,
            "Receipt should be applied exactly once",
        )
        after = snapshot(db)
        require(
            not call(db, replay=replay)["Changed"] and after == snapshot(db),
            "Repeated receipt changed stock",
        )
        trace = rows(
            db, "SELECT * FROM app.ForecastTrace ORDER BY AttemptID,IngredientID"
        )
        detail = [r for r in trace if r["RestockID"] == doc]
        require(len(detail) == 9, "Missing feedback")
        expected = {
            i: q
            for i, q in db.execute(
                "SELECT IngredientID,SuggestedQty FROM app.restock_suggestion WHERE RunID=?",
                rid,
            )
        }
        for r, (i, old, res), (j, new, res2) in zip(
            detail, before["stock"], after["stock"], strict=True
        ):
            require(
                i == j == r["IngredientID"]
                and old == r["StockBefore"]
                and new == r["StockAfter"]
                and res == res2
                and new - old == r["ActualQty"] == r["SuggestedQty"] == expected[i],
                "Receipt line mismatch",
            )
        changes = {i: q for i, q in expected.items() if q > 0}
        for key, count in [
            ("app.Restock", 1),
            ("app.RestockLine", len(changes)),
            ("app.StockAudit", len(changes)),
            ("dbo.StockMovement", len(changes)),
        ]:
            require(after[key] - before[key] == count, "Incorrect change count: " + key)
        movements = rows(
            db,
            f"""SELECT MovementID,IngredientID,Kind,Delta,EmployeeID,Note,CreatedAt FROM dbo.StockMovement
         WHERE Kind='INBOUND' AND Note LIKE N'补货单 {doc} %' ORDER BY IngredientID""",
        )
        require(
            {m["IngredientID"]: m["Delta"] for m in movements} == changes,
            "Ledger mismatch",
        )
        receipts = rows(
            db,
            f"""SELECT d.RestockID,d.EmployeeID,d.Status,d.Note,d.CreatedAt,d.ReceivedAt,l.IngredientID,l.Quantity
          FROM app.Restock d JOIN app.RestockLine l ON d.RestockID=l.RestockID WHERE d.RestockID={doc} ORDER BY l.IngredientID""",
        )
        require(
            {
                r["IngredientID"]: r["Quantity"]
                for r in receipts
                if r["Status"] == "RECEIVED"
            }
            == changes,
            "Document mismatch",
        )
        mapping = rows(
            db,
            """SELECT a.RunID,a.RestockID,m.ProductID,p.ProductName,p.CupSize,r.NonnegativePrediction,r.PlannedCups,
             m.IngredientID,i.IngredientName,i.Unit,m.PerCup,m.RequiredQty
             FROM app.restock_attempt a JOIN app.prediction_material m ON m.RunID=a.RunID
             JOIN app.prediction_result r ON r.ProductID=m.ProductID AND r.RunID=m.RunID
             JOIN dbo.Product p ON p.ProductID=m.ProductID JOIN dbo.Ingredient i ON i.IngredientID=m.IngredientID
             WHERE a.Status='RECEIVED' ORDER BY m.IngredientID,m.ProductID""",
        )
        folder.mkdir(parents=True, exist_ok=True)
        for key, data in {
            "feedback": trace,
            "receipt": receipts,
            "movements": movements,
            "product_trace": mapping,
        }.items():
            write_csv(folder, key, data)
        summary = dict(
            database=name,
            date=str(DAY),
            replay=replay,
            eligible=valid,
            selected=rid,
            incomplete_excluded=True,
            rejected=rejected,
            concurrent=replies,
            repeat_unchanged=True,
            received=len(changes),
            skipped=9 - len(changes),
            before=before,
            after=after,
        )
        report = json.dumps(summary, default=str, indent=2)
        (folder / "checks.json").write_text(report + "\n", encoding="utf-8")
        print(
            "PASS",
            rid,
            doc,
            len(changes),
            "receipt lines",
            len(mapping),
            "recipe lines",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=Path("result/generated/week17"))
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Use 2026-12-28 only in this historical experiment",
    )
    args = parser.parse_args()
    verify(args.database, args.output, args.replay)
