"""Build the fixed Week 15 snapshot in a fresh local SQL Server test database."""

import argparse
from datetime import date, datetime, time, timedelta
import json
import os
from pathlib import Path
import random
import re
import sys

import pyodbc

ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "sql/stage4"
sys.path.insert(0, str(ROOT / "webapp"))
from manage import init  # noqa: E402
from tea_shop.db import OPTIONS, base_connection  # noqa: E402

START = date(2026, 9, 29)
SEED = 20261228
DEFAULT_DB = "TeaShopTest_W15_20261227"
WEIGHTS = {
    "TEA-M": 19,
    "TEA-L": 11,
    "MILK-M": 13,
    "JASMINE-M": 9,
    "OOLONG-L": 3,
    "LEMON-L": 9,
    "PEACH-M": 7,
    "PEARL-M": 17,
    "OOLONG-MILK-L": 12,
}


def configure(name):
    if not re.fullmatch(r"TeaShopTest_W15_[A-Za-z0-9_]{1,40}", name):
        raise ValueError("Use a new TeaShopTest_W15_* database")
    os.environ.update(
        TEA_SERVER=r".\SQLEXPRESS",
        TEA_TRUST_CERTIFICATE="yes",
        TEA_DRIVER="ODBC Driver 18 for SQL Server",
    )


def calendar():
    for i in range(90):
        day = START + timedelta(days=i)
        yield dict(
            d=day.isoformat(),
            dow=day.isoweekday(),
            weekend=int(day.weekday() >= 5),
            holiday=int(date(2026, 10, 1) <= day <= date(2026, 10, 7)),
            makeup=int(day == date(2026, 10, 10)),
            part="train" if i < 72 else "test",
        )


def orders(products):
    rng = random.Random(SEED)
    ids = [p[0] for p in products]
    weights = [WEIGHTS[p[1]] for p in products]
    for i, day in enumerate(calendar()):
        multiplier = (
            1.72
            if day["holiday"]
            else 1.32
            if day["weekend"] and not day["makeup"]
            else 1
        )
        count = round((65 + i * 0.08) * multiplier * rng.uniform(0.87, 1.13))
        opening = datetime.combine(date.fromisoformat(day["d"]), time(9))
        for minute in sorted(rng.sample(range(750), count)):
            basket = {}
            cups = rng.choices([1, 2, 3, 4], weights=[56, 29, 11, 4])[0]
            for pid in rng.choices(ids, weights, k=cups):
                basket[pid] = basket.get(pid, 0) + 1
            yield dict(
                time=(opening + timedelta(minutes=minute)).isoformat(),
                cancel=int(rng.random() < 0.04),
                items=list(basket.items()),
            )


def build(name):
    configure(name)
    init(name)  # Existing project installer refuses to overwrite a database.
    conn = pyodbc.connect(base_connection(name) + ";LongAsMax=Yes", autocommit=False)
    try:
        conn.execute(OPTIONS).close()
        products = conn.execute(
            "SELECT ProductID,ProductCode FROM dbo.Product WHERE IsActive=1 ORDER BY ProductID"
        ).fetchall()
        if sorted(p[1] for p in products) != sorted(WEIGHTS):
            raise ValueError("Menu differs from Week 15 catalog")
        payload = list(orders(products))
        conn.execute("BEGIN TRAN").close()
        conn.execute(
            (SQL / "load_history.sql").read_text(encoding="utf-8"),
            json.dumps(list(calendar())),
            json.dumps(payload),
        ).close()
        conn.execute((SQL / "feature_dataset.sql").read_text(encoding="utf-8")).close()
        actual = conn.execute(
            "SELECT COUNT(*) FROM dbo.SalesOrder WHERE OrderNo LIKE 'W15-%'"
        ).fetchval()
        if (
            actual != len(payload)
            or conn.execute("SELECT COUNT(*) FROM app.FeatureDataset").fetchval() != 810
        ):
            raise ValueError("Incomplete history")
        conn.execute("COMMIT").close()
        conn.commit()
        print(name, actual, "orders loaded")
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DEFAULT_DB)
    build(parser.parse_args().database)
