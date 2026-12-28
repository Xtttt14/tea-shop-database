"""Call DeepSeek once per round. Never connect to the database here."""
import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
ENDPOINT = "https://api.deepseek.com/chat/completions"


def read(name):
    return (HERE / name).read_text(encoding="utf-8-sig")


def generate(version, destination):
    config = {}
    if (HERE / ".env").exists():
        for line in read(".env").splitlines():
            name, _, val = line.partition("=")
            config[name.strip()] = val.strip()
    key = os.getenv("DEEPSEEK_API_KEY") or config.get("DEEPSEEK_API_KEY")
    if not key:
        raise SystemExit("Set DEEPSEEK_API_KEY in analysis/nl2sql/.env")
    prompt = "\n\n".join([read(f"prompt_v{version}.txt"), read("schema_context.md"),
                          read("questions.txt"),
                          '请只返回 JSON 对象 {"questions":[{"id":1,"sql":"...","note":"..."}]}，'
                          '按题号升序覆盖全部15题。每条SQL不得有注释、GO或多条语句。'])
    request = {"model": os.getenv("DEEPSEEK_MODEL") or config.get("DEEPSEEK_MODEL", "deepseek-flash"),
               "messages": [{"role": "user", "content": prompt}],
               "response_format": {"type": "json_object"}, "temperature": 0,
               "max_tokens": 8192, "thinking": {"type": "disabled"}}
    if destination.exists():
        raise SystemExit("Use a new directory to preserve the previous round.")
    req = Request(ENDPOINT, json.dumps(request, ensure_ascii=False).encode(),
                  headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=240) as response:
            data = json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"DeepSeek HTTP {exc.code}. Check key, credit and model.") from None
    destination.mkdir(parents=True, exist_ok=False)
    raw = data["choices"][0]["message"]["content"]
    (destination / "raw.txt").write_text(raw, encoding="utf-8")
    meta = {k: data.get(k) for k in ("model", "created", "usage", "id")}
    meta["request"] = request
    (destination / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    items = json.loads(raw)["questions"]
    if [item["id"] for item in items] != list(range(1, 16)):
        raise ValueError("Expected questions 1–15 in order")
    for item in items:
        (destination / f"Q{item['id']:02}.sql").write_text(item["sql"], encoding="utf-8")
    print(data["model"], len(items))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=int, choices=[1, 2])
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    generate(args.version, args.destination)
