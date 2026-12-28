"""Run model SELECTs only on a per-request projection of authorized reports."""
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sqlite3
from threading import BoundedSemaphore
from time import monotonic
from urllib.request import Request, urlopen

from . import queries
from .errors import Problem, require
from .services import text

# Permission, user-visible scope, exposed columns. Never let the model choose
# a procedure name, connection role, or additional fields.
SOURCES = {
    "menu": (None, "在售菜单，CanOrder 为 1 表示可点",
             "ProductName CupSize Price CategoryName CanOrder"),
    "recent": ("CASHIER", "最近100笔订单，按订单编号倒序，非全量。Channel 为 ONLINE/COUNTER",
               "OrderNo Status Channel CreatedAt CompletedAt Payable"),
    "queue": ("MAKE", "制作队列，每行是订单明细，单数需按 OrderNo 去重",
              "OrderNo Status ProductName CupSize Quantity Sugar Temperature"),
    "stock": ("MANAGE", "原料库存，Available 可用量，Suggested 建议补货量",
              "IngredientName Unit OnHand Reserved Available Suggested"),
    "daily": ("MANAGE", "每日完成订单，ReceiptTotal 为实收营业额",
              "SalesDate OrderCount GoodsTotal DiscountTotal ReceiptTotal"),
    "products": ("MANAGE", "所选时段商品销量汇总，SalesAmount 为商品原额",
                 "ProductID ProductName SalesQuantity SalesAmount OrderCount"),
    "totals": ("MANAGE", "所选时段完成订单合计，ReceiptTotal 为实收营业额",
               "OrderCount SalesQuantity GoodsTotal DiscountTotal ReceiptTotal"),
}
SALES = {"daily": "items", "products": "products", "totals": "summary"}
SLOTS = BoundedSemaphore(2)


def model_query(question, schema):
    config = {}
    path = Path(__file__).resolve().parents[2] / "analysis/nl2sql/.env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() in ("DEEPSEEK_API_KEY", "DEEPSEEK_MODEL"):
                config[name.strip()] = value.strip()
    key = os.getenv("DEEPSEEK_API_KEY") or config.get("DEEPSEEK_API_KEY")
    require(key, "门店尚未配置 DeepSeek 密钥，请联系管理员。", "AI_CONFIG", 503)
    rules = f"""今天是 {date.today()}。将门店问题转换为一条 SQLite SELECT，只能使用下列一张表。
{schema}
返回 JSON 对象，键 source 为表名，sql 为查询。daily/products/totals 还必须提供 start 和 end，
均为 YYYY-MM-DD，首尾均含，默认最近7天，最多366天，表已按此区间筛选。
daily 仅有成交日。金额保留两位，列用简短中文别名。状态 PENDING待支付 PAID待制作 MAKING制作中
READY待取餐 COMPLETED已完成 CANCELLED已取消 REFUNDED已退款。只能查询，不生成写操作。
仅使用普通单表查询，FROM 后直接使用表名，不取表别名。允许 count sum avg min max round coalesce date substr，
禁止子查询、注释和多条语句。无法回答、越权或非查询问题返回空 JSON 对象。"""
    payload = {"model": os.getenv("DEEPSEEK_MODEL") or config.get("DEEPSEEK_MODEL") or "deepseek-flash",
               "messages": [{"role": "system", "content": rules}, {"role": "user", "content": question}],
               "temperature": 0, "max_tokens": 600, "thinking": {"type": "disabled"},
               "response_format": {"type": "json_object"}}
    request = Request("https://api.deepseek.com/chat/completions", json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=22) as response:
            result = json.loads(response.read(65536))
        return json.loads(result["choices"][0]["message"]["content"])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        if getattr(exc, "code", None) in (401, 402, 403):
            raise Problem("AI_CONFIG", "请联系管理员检查模型密钥、权限和余额。", 503) from None
        raise Problem("AI_UNAVAILABLE", "暂时无法获取模型回复，请稍后重试。", 502) from None


def snapshot(who, source, plan):
    scope = SOURCES[source][1]
    if source in SALES:
        try:
            start, end = (date.fromisoformat(plan[k]) for k in ("start", "end"))
        except (KeyError, TypeError, ValueError):
            raise Problem("AI_DATE", "请提供明确的起止日期。", 422) from None
        require(timedelta(0) <= end-start < timedelta(days=366), "请选择最多366天的时间段。", "AI_DATE", 422)
        rows = queries.management(who, "sales", dates=(str(start), str(end)))[SALES[source]]
        return ([rows] if source == "totals" else rows), f"{start} 至 {end} · {scope}"
    if source == "stock":
        data = queries.management(who, "stock")
    elif source == "recent":
        data = queries.orders(who)
    elif source == "queue":
        data = queries.queue(who)
    else:
        data = queries.catalog()
    return data["items"], scope


def cell(value):
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def select(source, rows, sql):
    fields = SOURCES[source][2].split()
    reads = set()

    def authorize(op, table, column, database, trigger):
        if op == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if op == sqlite3.SQLITE_READ and table == source and column in fields + [""]:
            reads.add(table)
            return sqlite3.SQLITE_OK
        if op == sqlite3.SQLITE_FUNCTION and column in (
                "count", "sum", "avg", "min", "max", "round", "coalesce", "date", "substr", "like"):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    with closing(sqlite3.connect(":memory:")) as db:
        numeric = {"Price", "CanOrder", "Quantity", "Payable", "OnHand", "Reserved",
                   "Available", "Suggested", "ProductID", "OrderCount", "GoodsTotal",
                   "DiscountTotal", "ReceiptTotal", "SalesQuantity", "SalesAmount"}
        definitions = [field + (" NUMERIC" if field in numeric else " TEXT") for field in fields]
        db.execute(f"CREATE TABLE {source} ({','.join(definitions)})")
        db.executemany(f"INSERT INTO {source} VALUES ({','.join('?' for _ in fields)})",
                       ([cell(row[k]) for k in fields] for row in rows))
        db.execute("PRAGMA query_only=ON")
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 16)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 16384)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 32)
        db.set_authorizer(authorize)
        deadline = monotonic() + 1
        db.set_progress_handler(lambda: monotonic() > deadline, 1000)
        try:
            cursor = db.execute(sql)
            if not reads:
                raise sqlite3.DatabaseError()
            result = cursor.fetchmany(51)
            if any(isinstance(v, bytes) or isinstance(v, float) and not (-1e100 < v < 1e100)
                   for row in result for v in row):
                raise sqlite3.DatabaseError()
            return {"columns": [c[0] for c in cursor.description], "rows": result[:50],
                    "truncated": len(result) > 50}
        except (sqlite3.Error, ValueError):
            raise Problem("AI_QUERY", "生成的查询无法执行，请换个问法。", 422) from None


def ask(who, data):
    require(who.kind == "EMPLOYEE" and who.permissions.intersection({"MANAGE", "MAKE", "CASHIER"}),
            "仅限门店人员使用。", "FORBIDDEN", 403)
    question = text(data.get("question"), "问题", 240)
    allowed = {name: info for name, info in SOURCES.items() if not info[0] or who.can(info[0])}
    schema = "\n".join(f"{name}({fields}) {scope}" for name, (_, scope, fields) in allowed.items())
    require(SLOTS.acquire(blocking=False), "查询繁忙，请稍后再试。", "AI_BUSY", 429)
    try:
        plan = model_query(question, schema)
        source = plan.get("source") if isinstance(plan, dict) else None
        require(isinstance(source, str) and source in allowed,
                "当前权限或数据范围无法回答，请参考推荐问题。", "AI_SCOPE", 422)
        sql = plan.get("sql")
        require(isinstance(sql, str) and len(sql) <= 2000 and re.match(r"^\s*SELECT\b", sql, re.I)
                and len(re.findall(r"\bSELECT\b", sql, re.I)) == 1
                and not re.search(r"--|/\*|\bJOIN\b|;\s*\S", sql, re.I)
                and re.search(rf'\bFROM\s+(?:{source}|"{source}"|\[{source}\])'
                              r'\s*(?=WHERE\b|GROUP\b|ORDER\b|LIMIT\b|;|$)', sql, re.I),
                "仅支持单表只读查询，请简化问题。", "AI_QUERY", 422)
        rows, scope = snapshot(who, source, plan)
        return {**select(source, rows, sql), "scope": scope, "sql": sql}
    finally:
        SLOTS.release()
