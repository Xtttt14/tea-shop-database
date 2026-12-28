"""Run a rollback case and a repeat, independently verify and export DB evidence."""

import argparse
from collections import Counter
from math import ceil, isclose, sqrt
from pathlib import Path
import json

from train_predict import DEFAULT_DB, TARGET, VERSION, connect, require, rows, run
from export_dataset import write_csv


def read(db, query, rid):
    return rows(db, query.replace("@rid", str(int(rid))))


def inventory(db):
    return [
        tuple(r)
        for r in db.execute(
            "SELECT IngredientID,OnHand,Reserved FROM dbo.Stock ORDER BY IngredientID"
        )
    ]


def verify(name, folder, first):
    db = connect(name)
    try:
        before = inventory(db)
        db.commit()
        first = first or run(name)
        failed = run(name, simulate_failure=True)
        last = run(name)
        require(first < failed < last, "Unexpected run sequence")
        log = rows(
            db,
            f"""SELECT * FROM app.prediction_run WHERE RunID IN ({first},{failed},{last}) ORDER BY RunID""",
        )
        require(
            [r["Status"] for r in log] == ["SUCCESS", "FAILED", "SUCCESS"]
            and "Simulated failure" in log[1]["ErrorMessage"],
            "Invalid statuses",
        )
        require(
            all(
                r["DataVersion"]
                == json.loads(VERSION.read_bytes())["sha256"]["full_dataset"]
                and r["ForecastDate"] == TARGET
                for r in log
            ),
            "Version/date mismatch",
        )
        files = {"runs": log}
        for table, order in [
            ("prediction_result", "ProductID"),
            ("prediction_test", "SalesDate,ProductID"),
            ("prediction_material", "ProductID,IngredientID"),
            ("restock_suggestion", "IngredientID"),
        ]:
            sql = f"SELECT * FROM app.{table} WHERE RunID=@rid ORDER BY {order}"
            require(not read(db, sql, failed), "Partial data left after rollback")
            previous = read(db, sql, first)
            current = read(db, sql, last)
            require(
                [{**r, "RunID": last} for r in previous] == current,
                "Repeat differed: " + table,
            )
            files[table] = current
        predictions = files["prediction_result"]
        tests = files["prediction_test"]
        suggestions = files["restock_suggestion"]
        require(
            len(predictions) == len(suggestions) == 9 and len(tests) == 162,
            "Missing results",
        )
        actual = {
            (d, p): q
            for d, p, q in db.execute(
                "SELECT SalesDate,ProductID,SalesQuantity FROM app.FeatureDataset WHERE Split='test'"
            )
        }
        require(
            actual == {(r["SalesDate"], r["ProductID"]): r["Actual"] for r in tests},
            "Test labels mismatch",
        )
        errors = []
        planned = {}
        for r in predictions:
            pid = r["ProductID"]
            planned[pid] = ceil(max(r["RawPrediction"], 0))
            require(planned[pid] == r["PlannedCups"], "Cup rounding mismatch")
            diff = [
                abs(t["Actual"] - t["Predicted"])
                for t in tests
                if t["ProductID"] == pid
            ]
            require(
                len(diff) == 18
                and isclose(sum(diff) / 18, r["TestMAE"])
                and isclose(sqrt(sum(e * e for e in diff) / 18), r["TestRMSE"]),
                "Metric mismatch",
            )
            errors.extend(diff)
        demand = Counter()
        materials = {}
        for pid, iid, qty in db.execute(
            "SELECT ProductID,IngredientID,Quantity FROM dbo.Recipe"
        ):
            demand[iid] += planned[pid] * qty
            materials[pid, iid] = (qty, planned[pid] * qty)
        require(
            materials
            == {
                (m["ProductID"], m["IngredientID"]): (m["PerCup"], m["RequiredQty"])
                for m in files["prediction_material"]
            },
            "Recipe mismatch",
        )
        policy = {
            i: ceil(t / 5)
            for i, t in db.execute(
                "SELECT IngredientID,Target FROM app.IngredientPolicy"
            )
        }
        require(
            before
            == inventory(db)
            == [(r["IngredientID"], r["OnHand"], r["Reserved"]) for r in suggestions],
            "Stock changed",
        )
        for s in suggestions:
            iid = s["IngredientID"]
            need = max(0, ceil(demand[iid] + policy[iid] - s["OnHand"] + s["Reserved"]))
            require(
                (demand[iid], policy[iid], need)
                == (s["Demand"], s["SafetyStock"], s["SuggestedQty"]),
                "Suggestion mismatch",
            )
        files["products"] = read(
            db,
            """SELECT r.RunID,p.ProductCode,p.ProductName,p.CupSize,r.RawPrediction,
          r.NonnegativePrediction,r.PlannedCups,r.TestMAE,r.TestRMSE FROM app.prediction_result r
          JOIN dbo.Product p ON r.ProductID=p.ProductID WHERE RunID=@rid ORDER BY r.ProductID""",
            last,
        )
        files["ingredients"] = read(
            db,
            """SELECT s.RunID,i.IngredientName,i.Unit,s.Demand,s.OnHand-s.Reserved AS Available,
          s.SafetyStock,s.SuggestedQty FROM app.restock_suggestion s JOIN dbo.Ingredient i
          ON i.IngredientID=s.IngredientID WHERE RunID=@rid ORDER BY i.IngredientID""",
            last,
        )
        summary = dict(
            database=name,
            run_ids=[first, failed, last],
            forecast_date=str(TARGET),
            data_version=log[-1]["DataVersion"],
            test_rows=len(errors),
            mae=sum(errors) / len(errors),
            rmse=sqrt(sum(e * e for e in errors) / len(errors)),
            predicted=sum(r["NonnegativePrediction"] for r in predictions),
            planned=sum(planned.values()),
            positive_suggestions=sum(s["SuggestedQty"] > 0 for s in suggestions),
            rollback="PASS",
            repeat="PASS",
            metrics="PASS",
            recipe="PASS",
            inventory_unchanged="PASS",
        )
        folder.mkdir(parents=True, exist_ok=True)
        for key, data in files.items():
            write_csv(folder, key, data)
        report = json.dumps(summary, indent=2)
        (folder / "checks.json").write_text(report + "\n", encoding="utf-8")
        print(report)
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DEFAULT_DB)
    parser.add_argument(
        "--first", type=int, help="Existing successful RunID to compare"
    )
    parser.add_argument("--output", type=Path, default=Path("result/generated/week16"))
    args = parser.parse_args()
    verify(args.database, args.output, args.first)
