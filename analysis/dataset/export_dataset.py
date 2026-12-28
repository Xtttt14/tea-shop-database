"""Validate DB history against daily sales and export versioned CSV evidence."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import timedelta
import hashlib
import json
from pathlib import Path
from statistics import mean

import pyodbc

from generate_history import DEFAULT_DB, START, SEED, base_connection, configure


def require(condition, description):
    if not condition:
        raise ValueError(description)


def rows(conn, sql):
    cursor = conn.execute(sql)
    names = [v[0] for v in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def write_csv(folder, name, data):
    path = folder / (name + ".csv")
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    with path.open(encoding="utf-8-sig", newline="") as f:
        require(
            list(csv.DictReader(f))
            == [
                {k: "" if v is None else str(v) for k, v in row.items()} for row in data
            ],
            "CSV round-trip failed: " + name,
        )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(data, lines, stock, recipes, closing):
    dates = [START + timedelta(days=i) for i in range(90)]
    products = sorted({r["ProductID"] for r in recipes})
    materials = {r["IngredientID"] for r in recipes}
    require(len(products) == 9 and len(materials) == 9, "Unexpected catalog")
    ingredients = defaultdict(list)
    for r in recipes:
        ingredients[r["ProductID"]].append((r["IngredientID"], r["Quantity"]))
    cups, consumed, statuses = Counter(), Counter(), {}
    for r in lines:
        statuses[r["OrderID"]] = r["Status"]
        if r["Status"] != "COMPLETED":
            require(r["CompletedAt"] is None, "Cancelled order with completion date")
            continue
        day, pid, qty = r["CompletedAt"].date(), r["ProductID"], r["Quantity"]
        require(day in dates and pid in products and qty > 0, "Invalid transaction")
        cups[day, pid] += qty
        for iid, unit in ingredients[pid]:
            consumed[day, iid] += unit * qty
    counts = Counter(statuses.values())
    require(set(counts) == {"COMPLETED", "CANCELLED"}, "Missing status sample")
    keys = [(r["SalesDate"], r["ProductID"]) for r in data]
    require(
        keys == [(d, p) for d in dates for p in products],
        "Grid missing, duplicated or out of order",
    )
    totals, zero, groups = Counter(), Counter(), defaultdict(list)
    for row in data:
        day, pid, n = row["SalesDate"], row["ProductID"], row["SalesQuantity"]
        require(
            all(v is not None and v != "" for v in row.values()), "Null/empty feature"
        )
        require(n == cups[day, pid] and n >= 0, f"Daily units mismatch {day} {pid}")
        require(
            row["Split"] == ("train" if day < dates[72] else "test"),
            "Invalid chronological split",
        )
        require(
            row["DayOfWeek"] == day.isoweekday()
            and row["IsWeekend"] == (day.weekday() >= 5)
            and row["IsHoliday"] == (day.month == 10 and day.day <= 7)
            and row["IsMakeupWorkday"] == (day.isoformat() == "2026-10-10"),
            "Calendar error",
        )
        totals[day] += n
        if not n:
            zero[pid] += 1
    require(sum(zero.values()) > 0, "No zero-sale example")
    for d in dates:
        kind = (
            "holiday"
            if d.month == 10 and d.day <= 7
            else (
                "weekend"
                if d.weekday() >= 5 and d.isoformat() != "2026-10-10"
                else "workday"
            )
        )
        groups[kind].append(totals[d])
    require(
        mean(groups["holiday"]) > mean(groups["weekend"]) > mean(groups["workday"]),
        "Demand pattern missing",
    )
    require(
        [(s["StockDate"], s["IngredientID"]) for s in stock]
        == [(d, i) for d in dates for i in sorted(materials)],
        "Incomplete stock",
    )
    last = {}
    for s in stock:
        d, i = s["StockDate"], s["IngredientID"]
        require(
            s["Opening"] == last.get(i, s["Opening"])
            and s["Used"] == consumed[d, i]
            and s["Closing"] == s["Opening"] + s["Inbound"] - s["Used"] >= 0,
            "Stock mismatch",
        )
        last[i] = s["Closing"]
    require(last == closing, "Final stock mismatch")
    return {
        "orders": dict(counts),
        "lines": len(lines),
        "cups": sum(totals.values()),
        "stock_rows": len(stock),
        "zero_rows": sum(zero.values()),
        "daily_sales": {
            k: {"days": len(v), "average": round(mean(v), 2)} for k, v in groups.items()
        },
        "product_sales": [
            {"id": p, "cups": sum(cups[d, p] for d in dates), "zeros": zero[p]}
            for p in products
        ],
    }


def export(name, folder):
    configure(name)
    conn = pyodbc.connect(base_connection(name))
    try:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ").close()
        data = rows(
            conn, "SELECT * FROM app.FeatureDataset ORDER BY SalesDate,ProductID"
        )
        lines = rows(
            conn,
            """SELECT o.OrderID,o.CreatedAt,o.CompletedAt,o.Status,i.LineNumber,
          i.ProductID,i.Quantity,i.UnitPrice FROM dbo.SalesOrder o JOIN dbo.OrderItem i ON o.OrderID=i.OrderID
          WHERE o.OrderNo LIKE 'W15-%' ORDER BY o.OrderID,i.LineNumber""",
        )
        stock = rows(
            conn, "SELECT * FROM app.DailyStock ORDER BY StockDate,IngredientID"
        )
        recipes = rows(
            conn,
            """SELECT r.ProductID,r.IngredientID,i.IngredientName,i.Unit,r.Quantity
                       FROM dbo.Recipe r JOIN dbo.Ingredient i ON i.IngredientID=r.IngredientID
                       ORDER BY r.ProductID,r.IngredientID""",
        )
        closing = {
            i: q for i, q in conn.execute("SELECT IngredientID,OnHand FROM dbo.Stock")
        }
        ledger = {
            i: q
            for i, q in conn.execute(
                "SELECT IngredientID,SUM(Delta) FROM dbo.StockMovement GROUP BY IngredientID"
            )
        }
        require(ledger == closing, "Movement ledger disagrees with stock")
        summary = validate(data, lines, stock, recipes, closing)
    finally:
        conn.close()
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "full_dataset": data,
        "order_lines": lines,
        "daily_stock": stock,
        "recipes": recipes,
    }
    for split in ("train", "test"):
        subset = files[split] = [r for r in data if r["Split"] == split]
        summary[split] = {
            "start": subset[0]["SalesDate"],
            "end": subset[-1]["SalesDate"],
            "rows": len(subset),
            "cups": sum(r["SalesQuantity"] for r in subset),
        }
    summary.update(
        database=name,
        seed=SEED,
        rows=len(data),
        checks="PASS",
        sha256={k: write_csv(folder, k, v) for k, v in files.items()},
    )
    report = json.dumps(summary, default=str, indent=2, ensure_ascii=False)
    (folder / "quality.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=Path("result/generated/week15"))
    args = parser.parse_args()
    export(args.database, args.output)
