"""Build an offline comparison from raw model output and observed SQL results."""
import json
from html import escape
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def read(path):
    return path.read_text(encoding="utf-8-sig")


def panel(folder, n, raw, result):
    sql = read(folder/f"Q{n:02}.sql")
    if raw["id"] != n or sql != raw["sql"]:
        raise ValueError(f"Unexpected edits in {folder} Q{n:02}")
    status = "结果一致" if result["match"] else "有差异" if result["executed"] else "未执行成功"
    table = escape(result.get("error", ""))
    if result["executed"]:
        head = "".join(f"<th>{escape(v)}</th>" for v in result["columns"])
        rows = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row)
                       + "</tr>" for row in result["rows"])
        table = f"<table><tr>{head}</tr>{rows}</table>"
    if not result["match"]:
        table += "<p>预期结果（按题目列顺序）</p><pre>" + escape(
            json.dumps(result["expected"], ensure_ascii=False)) + "</pre>"
    return f"""<section><h2>{folder.name} <b>{status}</b></h2>
    <p>{escape(raw['note'])}</p>{table}<pre>{escape(sql)}</pre></section>"""


def build(root):
    questions = read(HERE/"questions.txt").splitlines()
    rounds = []
    for folder in (root/"round1", root/"round2"):
        if folder.name == "round2" and not (folder/"results.json").exists():
            continue
        raw = json.loads(read(folder/"raw.txt"))["questions"]
        data = json.loads(read(folder/"results.json"))
        expected = json.loads(read(HERE/"expected.json"))
        if {k: v["expected"] for k, v in data["queries"].items()} != expected:
            raise ValueError(f"Re-evaluate {folder} with the current expected.json")
        rounds.append((folder, raw, data["queries"]))
    nav = "".join(f'<a href="#q{i:02}">{i:02}</a>' for i in range(1, 16))
    pages = []
    for n, title in enumerate(questions, 1):
        panels = "".join(panel(folder, n, raw[n-1], results[f"{n:02}"])
                         for folder, raw, results in rounds)
        pages.append(f'<article id="q{n:02}"><h1>{escape(title)}</h1><main>{panels}</main></article>')
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>茶序 · 第14周查询核对</title><style>
body{background:#f2f5f2;color:#163929;max-width:1500px;margin:32px auto;padding:0 3%;font:16px/1.6 "Microsoft YaHei",sans-serif}
header{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #acc5bd;padding-bottom:16px}
a{display:inline-block;text-decoration:none;color:#196552;padding:4px 9px}
a:hover{background:#cfe6dc}article{display:none}article:target,body:not(:has(:target)) #q01{display:block}
h1{font-size:23px;margin:22px 0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,500px),1fr));gap:22px}
section{background:white;border:1px solid #d7e2db;padding:22px;min-width:0;border-radius:12px}
h2{margin:0;font:700 19px/1.5 Consolas}b{float:right;color:#167355;font:600 15px "Microsoft YaHei"}
p{font-size:15px;color:#426256}table{width:100%;border-collapse:collapse;font:15px/1.6 Consolas,"Microsoft YaHei"}
td,th{text-align:left;padding:6px 10px;border-bottom:1px solid #dae7df}th{background:#e2f0e9}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.45 Consolas,monospace;background:#153d35;color:#effff9;padding:16px;border-radius:6px}
@media(max-width:950px){main{display:block}header{display:block}section{overflow:auto}}
</style><body><header><strong>茶序　/　第 14 周　·　SQL Server 查询核对</strong><nav>"""
    (root/"comparison.html").write_text(html+nav+"</nav></header>"+"".join(pages)+"</body></html>", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
