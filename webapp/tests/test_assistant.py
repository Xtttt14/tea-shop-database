from io import BytesIO
import json
import pytest
from conftest import signin, send
from tea_shop import assistant
from tea_shop.errors import Problem


def test_model_contract(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-only")
    plan = {"source": "menu", "sql": "SELECT Price FROM menu"}

    def reply(request, timeout):
        payload = json.loads(request.data)
        assert payload["messages"][1]["content"] == "价格"
        assert request.get_header("Authorization") == "Bearer test-only"
        return BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(plan)}}]}).encode())

    monkeypatch.setattr(assistant, "urlopen", reply)
    assert assistant.model_query("价格", "menu(Price)") == plan


@pytest.mark.parametrize("sql", [
    "DELETE FROM menu", "SELECT * FROM sqlite_master", "SELECT randomblob(5) FROM menu",
    "SELECT Phone FROM menu", "SELECT * FROM menu; DROP TABLE menu", "SELECT 1",
])
def test_read_only_projection(sql):
    with pytest.raises(Problem):
        assistant.select("menu", [], sql)


def test_limit():
    row = dict.fromkeys(assistant.SOURCES["menu"][2].split(), 1)
    result = assistant.select("menu", [row]*51, "SELECT Price FROM menu")
    assert len(result["rows"]) == 50 and result["truncated"]


@pytest.mark.parametrize("login,source", [
    ("cashier", "recent"), ("maker", "queue"), ("manager", "stock"),
    ("manager", "daily"), ("manager", "products"), ("manager", "totals"), ("maker", "menu"),
])
def test_question(client, monkeypatch, login, source):
    signin(client, login)

    def model(question, schema):
        assert question == "查询" and source + "(" in schema
        assert login == "manager" or "stock(" not in schema
        return {"source": source, "sql": f"SELECT COUNT(*) AS 数量 FROM {source}",
                "start": "2026-09-09", "end": "2026-09-10"}

    monkeypatch.setattr(assistant, "model_query", model)
    response = send(client, "/api/staff/ask", {"question": "查询"})
    assert response.status_code == 200, response.json
    assert response.json["data"]["columns"] == ["数量"]


def test_access(client, monkeypatch):
    def ask():
        return send(client, "/api/staff/ask", {"question": "库存"}).status_code

    monkeypatch.setattr(assistant, "model_query", lambda *_: {"source":"stock","sql":"SELECT * FROM stock"})
    assert ask() == 401
    signin(client, "member1")
    assert ask() == 403
    signin(client, "cashier")
    assert ask() == 422
    assert client.post("/api/staff/ask", json={}).status_code == 403
