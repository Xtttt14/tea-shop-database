"""Week 16: evaluate one-day forecasts, refit, persist and suggest ingredients."""

import argparse
from collections import defaultdict
import csv
from datetime import date, timedelta
import hashlib
import io
import json
from math import ceil, isfinite
from pathlib import Path
import sys

import numpy as np
import pyodbc
import sklearn
from sklearn.linear_model import LinearRegression

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "dataset"))
from generate_history import DEFAULT_DB, ROOT, SQL, START, base_connection, configure  # noqa: E402
from export_dataset import rows, require  # noqa: E402

VERSION = ROOT / "result/stage4/dataset/quality.json"
TARGET = START + timedelta(days=90)
SPEC = "v1: weekend excluding makeup, holiday, lag1, lag7, prior7_mean; safety=ceil(0.2*Target)"


def script(name):
    return (SQL / name).read_text(encoding="utf-8-sig")


def fingerprint(data):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return hashlib.sha256(buf.getvalue().encode("utf-8-sig")).hexdigest()


def validate(data):
    require(len(data) == 810, "Expected 90 dates x 9 products")
    products = defaultdict(list)
    for r in data:
        series = products[r["ProductID"]]
        day = START + timedelta(days=len(series))
        require(
            r["SalesDate"] == day
            and r["Split"] == ("train" if len(series) < 72 else "test"),
            "Missing, duplicate or misplaced day",
        )
        require(
            all(x is not None for x in r.values()) and r["SalesQuantity"] >= 0,
            "Missing or negative sales",
        )
        series.append(r)
    require(
        len(products) == 9 and all(len(s) == 90 for s in products.values()),
        "Insufficient product samples",
    )
    return products


def features(history, day):
    # history contains only observations strictly before day.
    require(len(history) >= 7, "Need seven prior observations")
    weekend = int(day["IsWeekend"] and not day["IsMakeupWorkday"])
    return [weekend, day["IsHoliday"], history[-1], history[-7], sum(history[-7:]) / 7]


def plan(raw):
    require(isfinite(raw), "Invalid regression output")
    value = max(0.0, raw)
    return value, ceil(value)


def predict(series):
    y = [r["SalesQuantity"] for r in series]
    x = [features(y[:i], series[i]) for i in range(7, 90)]
    model = LinearRegression().fit(x[:65], y[7:72])
    # Fixed evaluation model, rolling one-day information set.
    raw = model.predict(x[65:])
    tests = []
    errors = []
    for r, value in zip(series[72:], raw, strict=True):
        pred, _ = plan(float(value))
        actual = r["SalesQuantity"]
        tests.append((r["SalesDate"], actual, float(value), pred))
        errors.append(pred - actual)
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(np.square(errors))))
    # Only after evaluation: all 83 eligible historical rows for the final fit.
    model.fit(x, y[7:])
    require(
        TARGET == date(2026, 12, 28),
        "Supply next-day calendar for a different snapshot",
    )
    tomorrow = dict(
        IsWeekend=int(TARGET.weekday() >= 5), IsHoliday=0, IsMakeupWorkday=0
    )
    value = float(model.predict([features(y, tomorrow)])[0])
    return (value, *plan(value), mae, rmse), tests


def connect(name):
    configure(name)
    return pyodbc.connect(base_connection(name), timeout=8)


def run(name, simulate_failure=False):
    db = connect(name)
    try:
        db.execute(script("prediction.sql")).close()
        rid = db.execute(
            """INSERT app.prediction_run
          (ForecastDate,TrainStart,EvaluationTrainEnd,TrainEnd,ModelName,FeatureSpec)
          OUTPUT inserted.RunID VALUES (?,?,?,?,?,?)""",
            TARGET,
            START,
            START + timedelta(days=71),
            TARGET - timedelta(days=1),
            f"sklearn {sklearn.__version__} LinearRegression",
            SPEC,
        ).fetchval()
        db.commit()
        version = None
        try:
            db.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE").close()
            data = rows(
                db, "SELECT * FROM app.FeatureDataset ORDER BY SalesDate,ProductID"
            )
            products = validate(data)
            version = fingerprint(data)
            require(
                version == json.loads(VERSION.read_bytes())["sha256"]["full_dataset"],
                "Week 15 snapshot changed",
            )
            for pid, series in products.items():
                result, tests = predict(series)
                db.execute(
                    """INSERT app.prediction_result
                 (RunID,ProductID,RawPrediction,NonnegativePrediction,PlannedCups,TestMAE,TestRMSE)
                 VALUES (?,?,?,?,?,?,?)""",
                    rid,
                    pid,
                    *result,
                ).close()
                cursor = db.cursor()
                cursor.executemany(
                    """INSERT app.prediction_test
                 (RunID,ProductID,SalesDate,Actual,RawPrediction,Predicted)
                 VALUES (?,?,?,?,?,?)""",
                    [(rid, pid, *t) for t in tests],
                )
                cursor.close()
            db.execute(script("suggest.sql"), rid).close()
            if simulate_failure:
                raise RuntimeError("Simulated failure after suggestions, before commit")
            db.execute(
                """UPDATE app.prediction_run SET DataVersion=?,Status='SUCCESS',
                         FinishedAt=SYSDATETIME() WHERE RunID=?""",
                version,
                rid,
            ).close()
            db.commit()
        except Exception as error:
            db.rollback()
            db.execute(
                """UPDATE app.prediction_run SET DataVersion=?,Status='FAILED',
                        ErrorMessage=?,FinishedAt=SYSDATETIME() WHERE RunID=?""",
                version,
                f"{type(error).__name__}: {error}"[:1500],
                rid,
            ).close()
            db.commit()
            if not (simulate_failure and str(error).startswith("Simulated failure")):
                raise
        return rid
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DEFAULT_DB)
    args = parser.parse_args()
    print("SUCCESS RunID", run(args.database))
