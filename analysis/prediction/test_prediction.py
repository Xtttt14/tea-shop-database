"""Offline replay of the submitted Week 16 evidence."""

import csv
from datetime import date
from math import nan
import unittest

from train_predict import ROOT, features, fingerprint, plan, predict, validate

EVIDENCE = ROOT / "result/stage4"


def load(path):
    with (EVIDENCE / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load("dataset/full_dataset.csv")
        for r in cls.data:
            r["SalesDate"] = date.fromisoformat(r["SalesDate"])
            for key in (
                "ProductID",
                "IsWeekend",
                "IsHoliday",
                "IsMakeupWorkday",
                "SalesQuantity",
            ):
                r[key] = int(r[key])
        cls.products = validate(cls.data)

    def test_replay(self):
        run = load("prediction/runs.csv")[-1]
        self.assertEqual(fingerprint(self.data), run["DataVersion"])
        tests = load("prediction/prediction_test.csv")
        for row in load("prediction/prediction_result.csv"):
            pid = row["ProductID"]
            result, trial = predict(self.products[int(pid)])
            for v, k in zip(
                result,
                (
                    "RawPrediction",
                    "NonnegativePrediction",
                    "PlannedCups",
                    "TestMAE",
                    "TestRMSE",
                ),
                strict=True,
            ):
                self.assertAlmostEqual(v, float(row[k]))
            persisted = [t for t in tests if t["ProductID"] == pid]
            for (d, y, raw, pred), t in zip(trial, persisted, strict=True):
                self.assertEqual((str(d), y), (t["SalesDate"], int(t["Actual"])))
                self.assertAlmostEqual(raw, float(t["RawPrediction"]))
                self.assertAlmostEqual(pred, float(t["Predicted"]))

    def test_no_future_labels(self):
        original = self.products[1]
        _, before = predict(original)
        changed = [dict(r) for r in original]
        for r in changed[80:]:
            r["SalesQuantity"] += 200
        _, after = predict(changed)
        # The target for day 81 changed, but its forecast and all earlier forecasts must not.
        self.assertEqual([r[2] for r in before[:9]], [r[2] for r in after[:9]])

    def test_calendar_and_lags(self):
        day = dict(IsWeekend=1, IsMakeupWorkday=1, IsHoliday=0)
        self.assertEqual(features(list(range(1, 8)), day), [0, 0, 7, 1, 4])
        with self.assertRaises(ValueError):
            features([1] * 6, day)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            validate(self.data[:-1])
        with self.assertRaises(ValueError):
            validate([dict(self.data[0], SalesQuantity=-1)] + self.data[1:])
        with self.assertRaises(ValueError):
            validate([dict(self.data[0], Split="test")] + self.data[1:])

    def test_rounding(self):
        self.assertEqual(plan(-0.1), (0, 0))
        self.assertEqual(plan(3.2), (3.2, 4))
        self.assertEqual(plan(3.0), (3, 3))
        with self.assertRaises(ValueError):
            plan(nan)


if __name__ == "__main__":
    unittest.main()
