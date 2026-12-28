"""Offline checks using the submitted CSV files, without SQL Server."""

from datetime import date, datetime
from decimal import Decimal
import csv
import hashlib
import json
import unittest

from generate_history import ROOT, orders
from export_dataset import validate

FOLDER = ROOT / "result/stage4/dataset"


def read(name, converters):
    with (FOLDER / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return [
            {k: converters.get(k, str)(v) if v else None for k, v in r.items()}
            for r in csv.DictReader(stream)
        ]


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.types = dict.fromkeys(
            "ProductID DayOfWeek IsWeekend IsHoliday IsMakeupWorkday SalesQuantity".split(),
            int,
        )
        cls.types["SalesDate"] = date.fromisoformat
        cls.data = read("full_dataset", cls.types)
        cls.lines = read(
            "order_lines",
            dict(
                OrderID=int,
                ProductID=int,
                Quantity=int,
                CompletedAt=datetime.fromisoformat,
            ),
        )
        cls.stock = read(
            "daily_stock",
            dict(
                StockDate=date.fromisoformat,
                IngredientID=int,
                Opening=Decimal,
                Closing=Decimal,
                Used=Decimal,
                Inbound=Decimal,
            ),
        )
        cls.recipes = read(
            "recipes", dict(ProductID=int, IngredientID=int, Quantity=Decimal)
        )
        cls.closing = {r["IngredientID"]: r["Closing"] for r in cls.stock}
        cls.report = json.loads((FOLDER / "quality.json").read_bytes())

    def check_data(self, data):
        return validate(data, self.lines, self.stock, self.recipes, self.closing)

    def test_files(self):
        for name, digest in self.report["sha256"].items():
            self.assertEqual(
                hashlib.sha256((FOLDER / (name + ".csv")).read_bytes()).hexdigest(),
                digest,
            )
        self.assertEqual(
            read("train", self.types) + read("test", self.types), self.data
        )
        for k, v in self.check_data(self.data).items():
            self.assertEqual(v, self.report[k])

    def test_seed_replay(self):
        menu = sorted({(r["ProductID"], r["ProductCode"]) for r in self.data})
        expected = [
            (o["time"], o["cancel"], pid, n)
            for o in orders(menu)
            for pid, n in o["items"]
        ]
        actual = [
            (
                r["CreatedAt"].replace(" ", "T"),
                int(r["Status"] == "CANCELLED"),
                r["ProductID"],
                r["Quantity"],
            )
            for r in self.lines
        ]
        self.assertEqual(expected, actual)

    def test_reject_missing_zero(self):
        with self.assertRaisesRegex(ValueError, "Grid"):
            self.check_data([r for r in self.data if r["SalesQuantity"]])

    def test_reject_wrong_split(self):
        with self.assertRaisesRegex(ValueError, "chronological"):
            self.check_data(self.data[:-1] + [dict(self.data[-1], Split="train")])

    def test_reject_wrong_quantity(self):
        with self.assertRaisesRegex(ValueError, "Daily units"):
            self.check_data([dict(self.data[0], SalesQuantity=999)] + self.data[1:])


if __name__ == "__main__":
    unittest.main()
