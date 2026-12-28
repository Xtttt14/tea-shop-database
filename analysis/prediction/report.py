"""Build a standalone, script-free HTML comparison from SQL Server exports."""

import argparse
import csv
from html import escape
import json
from math import ceil
from pathlib import Path


def chart(points):
    top = (
        ceil(max(max(float(r["Actual"]), float(r["Predicted"])) for r in points) / 4)
        * 4
    )
    svg = [
        '<svg viewBox="0 0 960 285" role="img" aria-label="测试期实际销量与预测销量，单位杯">'
    ]
    for i in range(5):
        y = 240 - 53 * i
        svg.append(
            f'<path d="M44 {y}H936" stroke="#dce7e4"/><text x="20" y="{y + 5}">{i * top // 4}</text>'
        )
    for j, r in enumerate(points):
        svg.append(f'<text x="{48 + 52 * j}" y="270">{r["SalesDate"][8:]}日</text>')
    for key, color in [("Actual", "#116957"), ("Predicted", "#c65920")]:
        coords = [
            (48 + 52 * j, 240 - 212 * float(r[key]) / top) for j, r in enumerate(points)
        ]
        positions = " ".join(f"{x},{y:.2f}" for x, y in coords)
        svg.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{positions}"/>'
        )
        for (x, y), r in zip(coords, points):
            svg.append(
                f'<circle cx="{x}" cy="{y:.2f}" r="4" fill="{color}"><title>{r["SalesDate"]}　{float(r[key]):.2f} 杯</title></circle>'
            )
    return "".join(svg) + "</svg>"


def build(folder):
    def load(name):
        with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    info = json.loads((folder / "checks.json").read_bytes())
    tests = load("prediction_test")
    results = load("prediction_result")
    names = load("products")
    styles, controls, panels = [], [], []
    for p, r in zip(names, results, strict=True):
        pid = int(r["ProductID"])
        points = [t for t in tests if int(t["ProductID"]) == pid]
        name = escape(p["ProductName"] + " · " + p["CupSize"])
        checked = " checked" if not controls else ""
        controls.append(
            f'<input id="i{pid}" name="sku" type="radio"{checked}><label for="i{pid}">{name}</label>'
        )
        styles.append(f"#i{pid}:checked ~ #panel{pid}{{display:block}}")
        panels.append(f"""<section id="panel{pid}"><h2>{name}　·　次日预测 {float(r["NonnegativePrediction"]):.2f} 杯</h2>
        <p>12 月 10 至 27 日　<strong>● 实际销量</strong>　<b>● 预测销量</b>　平均绝对误差 {float(r["TestMAE"]):.2f} 杯</p>
        {chart(points)}</section>""")
    table = ""
    for r in load("ingredients"):
        table += (
            "<tr><td>"
            + escape(r["IngredientName"])
            + "（"
            + escape(r["Unit"])
            + "）</td>"
        )
        table += (
            "".join(
                f"<td>{float(r[k]):,.0f}</td>"
                for k in ("Demand", "Available", "SafetyStock", "SuggestedQty")
            )
            + "</tr>"
        )
    css = """
    body{max-width:1030px;margin:36px auto;padding:0 4%;background:#f3f6f2;color:#163e35;font:16px/1.55 "Microsoft YaHei",sans-serif}
    section,table{background:white;border-radius:15px;padding:16px 24px;margin:20px 0;width:100%;box-sizing:border-box}
    section{display:none}h1{margin:6px 0}h2{font-size:20px;margin:8px 0}p{color:#47625b}
    label{display:inline-block;cursor:pointer;padding:6px 13px;margin:4px 6px 4px 0;border-radius:6px;border:1px solid #acc7bd}
    input{position:absolute;opacity:0}input:checked+label{background:#14594c;color:white}input:focus-visible+label{outline:3px solid #bf7425}
    svg{width:100%;display:block}text{font-size:14px;text-anchor:middle;fill:#475f59}strong{color:#116957}b{color:#c65920}
    td,th{text-align:right;border-bottom:1px solid #dae7df;padding:8px 3px;font-variant-numeric:tabular-nums}
    td:first-child,th:first-child{text-align:left}td:last-child{font-weight:bold;color:#116957}div{overflow-x:auto}table{min-width:540px}
    """
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>茶序 · 次日备料</title><style>{css}{"".join(styles)}</style><body>
    茶序　/　第 16 周　·　合成数据　/　运行 #{info["run_ids"][-1]}
    <h1>{info["forecast_date"]} 销量预测与备料</h1>
    <p>预测合计 {info["predicted"]:.2f} 杯，逐款向上取整后按 {info["planned"]} 杯备料。测试集共 {info["test_rows"]} 条，平均绝对误差 {info["mae"]:.2f} 杯。</p>
    {"".join(controls)}{"".join(panels)}
    <h2>全店原料补货建议</h2><p>汇总全部商品，安全库存取原料目标库存的 20%。本次仅计算建议，未执行入库。</p>
    <div><table><tr><th>原料（单位）</th><th>预计用量</th><th>可用库存</th><th>安全库存</th><th>建议补货</th></tr>{table}</table></div></body></html>"""
    (folder / "forecast.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
