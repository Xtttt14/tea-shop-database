"""Reproduce weeks 15–17 on a new disposable course database. Never calls an LLM."""

from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pyodbc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis/dataset"))
from generate_history import configure, base_connection  # noqa: E402


def main():
    name = "TeaShopTest_W15_" + uuid4().hex
    configure(name)
    out = ROOT / "result/generated" / name
    out.mkdir(parents=True)

    def execute(path, *args):
        subprocess.run(
            [sys.executable, "-u", ROOT / "analysis" / path, *args],
            cwd=ROOT,
            check=True,
        )

    with closing(
        pyodbc.connect(base_connection("master"), autocommit=True, timeout=8)
    ) as master:
        if master.execute("SELECT DB_ID(?)", name).fetchval() is not None:
            raise ValueError("Unexpected database name collision")
        execute("dataset/generate_history.py", "--database", name)
        try:
            for script, folder in [
                ("dataset/export_dataset.py", "dataset"),
                ("prediction/verify.py", "prediction"),
                ("restock/verify.py", "restock"),
            ]:
                args = ["--database", name, "--output", out / folder]
                if folder == "restock":
                    args.append("--replay")
                execute(script, *args)
            execute("prediction/report.py", out / "prediction")
            for path, fields in [
                ("dataset/quality.json", ["sha256"]),
                (
                    "prediction/checks.json",
                    ["planned", "positive_suggestions", "data_version"],
                ),
                ("restock/checks.json", ["received", "skipped", "repeat_unchanged"]),
            ]:
                expected = json.loads((ROOT / "result/stage4" / path).read_bytes())
                actual = json.loads((out / path).read_bytes())
                if any(expected[k] != actual[k] for k in fields):
                    raise ValueError("Replay differs from submitted snapshot: " + path)
            print("PASS weeks 15-17", out)
        finally:
            # The only drop target is the unique new DB successfully initialized above.
            master.execute(f"DROP DATABASE [{name}]").close()


if __name__ == "__main__":
    main()
