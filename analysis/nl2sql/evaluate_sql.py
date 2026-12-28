"""Run reviewed queries against a disposable SQL Server database, never the app DB."""
import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re
from uuid import uuid4

import pyodbc

pyodbc.pooling = False
HERE = Path(__file__).resolve().parent
SQL = HERE.parents[1] / "sql"
TABLES = "Product Ingredient Stock Recipe Member SalesOrder OrderItem".split()


def load(path):
    return path.read_text(encoding="utf-8-sig")


def setup(db):
    for path in [SQL/"01-schema.sql", SQL/"constraint.sql", SQL/"02-seed.sql", HERE/"fixture.sql"]:
        for batch in re.split(r"^\s*GO\s*$", load(path), flags=re.M | re.I):
            if batch.strip() and batch.strip() != "USE TeaShopCourse;":
                db.execute(batch).close()
    db.execute("CREATE USER week14_reader WITHOUT LOGIN").close()
    for table in TABLES:
        db.execute(f"GRANT SELECT ON dbo.[{table}] TO week14_reader").close()
    db.execute("EXECUTE AS USER='week14_reader' WITH NO REVERT").close()


def value(v):
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def query(db, sql, expected):
    result = {"executed": False, "match": False, "expected": expected}
    statement = sql.strip().rstrip(";")
    if (not re.match(r"^(SELECT|WITH)\b", statement, re.I) or
            re.search(r";|--|/\*|\b(INTO|EXEC(UTE)?|INSERT|DELETE|UPDATE|MERGE|DROP|ALTER|"
                      r"CREATE|OPENROWSET|OPENQUERY|OPENDATASOURCE|BULK|REVERT|USE)\b", statement, re.I)):
        return dict(result, error="Rejected by single-query filter")
    try:
        cursor = db.execute(statement)
        rows = [list(map(value, row)) for row in cursor.fetchmany(501)]
        result.update(columns=[c[0] for c in cursor.description], rows=rows,
                      executed=True, match=rows == expected)
        cursor.close()
    except pyodbc.Error as error:
        result["error"] = str(error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--reviewed", action="store_true", help="SQL was reviewed before execution")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.folder and not args.reviewed:
        parser.error("Review each SQL file before passing --reviewed")
    expected = json.loads(load(HERE/"expected.json"))
    if set(expected) != {f"{i:02}" for i in range(1, 16)}:
        raise ValueError("expected.json must contain exactly questions 01-15")
    conn = (r"DRIVER={ODBC Driver 18 for SQL Server};SERVER=.\SQLEXPRESS;"
            "Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;DATABASE=")
    name = "Week14_" + uuid4().hex
    admin = pyodbc.connect(conn+"master", autocommit=True, timeout=6)
    admin.execute(f"CREATE DATABASE [{name}]").close()
    try:
        db = pyodbc.connect(conn+name, autocommit=True, timeout=6)
        try:
            db.timeout = 10
            setup(db)
            report = {"time": datetime.now().isoformat(timespec="seconds"),
                      "version": db.execute("SELECT @@VERSION").fetchval(), "queries": {}}
            if not args.folder:
                print(db.execute("SELECT Status, COUNT(*), SUM(Payable) FROM dbo.SalesOrder GROUP BY Status").fetchall())
                return
            for key, target in expected.items():
                sql = load(args.folder/f"Q{key}.sql")
                row = query(db, sql, target)
                report["queries"][key] = row
                print(key, row["executed"], row["match"], row.get("error", ""))
            rows = report["queries"].values()
            print(f"Executed {sum(r['executed'] for r in rows)}/{len(rows)}, "
                  f"matched {sum(r['match'] for r in rows)}/{len(rows)}")
            output = args.output or args.folder/"results.json"
            output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        finally:
            db.close()
    finally:
        admin.execute(f"DROP DATABASE [{name}]").close()
        admin.close()


if __name__ == "__main__":
    main()
