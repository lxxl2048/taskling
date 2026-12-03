"""Self-tests that need no network and no API key: python test_taskling.py

Model providers are tested against a throwaway HTTP server on localhost. All files go to a
temporary TASKLING_HOME, so a real installation's data is never touched.
"""
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = tempfile.mkdtemp(prefix="taskling-test-")
os.environ["TASKLING_HOME"] = HOME

import ai  # noqa: E402  (must come after TASKLING_HOME is set)
import i18n  # noqa: E402
import settings as config  # noqa: E402
from ai import ModelUnavailable, anthropic_model, make_model, openai_compatible  # noqa: E402
from parser import (  # noqa: E402
    DATE_OR_DETAIL,
    extract_json,
    looks_like_reschedule,
    parse_changes,
    parse_reply,
    parse_typed,
    plan_reschedule,
    understand,
)
from store import GoogleTasksStore, LocalStore, from_google, google_body  # noqa: E402

i18n.set_language("en")


def raises(error_type, action):
    """True if action() raises error_type."""
    try:
        action()
    except error_type:
        return True
    return False


# ---------- parsing ----------

def test_parse_typed():
    today = "2026-11-03"
    assert parse_typed("买票", today) == {"title": "买票"}
    assert parse_typed("买票 @11-20", today) == {"title": "买票", "due": "2026-11-20"}
    assert parse_typed("买票 @1-5", today) == {"title": "买票", "due": "2027-01-05"}
    assert parse_typed("buy tickets @2026-12-01", today) == {"title": "buy tickets", "due": "2026-12-01"}
    assert parse_typed("mail a@b.com", today) == {"title": "mail a@b.com"}
    assert parse_typed("odd @13-40", today) == {"title": "odd @13-40"}
    assert parse_typed("   ", today) is None


def test_model_gate():
    for text in ["下周五前买票", "明天交作业", "买票，记得比价", "11月20号买票", "buy tickets tomorrow",
                 "send report by Friday", "dentist next week", "pay rent in 3 days", "call mom on Dec 5"]:
        assert DATE_OR_DETAIL.search(text), text
    for text in ["买牛奶", "双11 · 新鞋", "回看 ArtCraft 进度", "buy milk", "fix the bike"]:
        assert not DATE_OR_DETAIL.search(text), text


def test_extract_json_and_parse_reply():
    assert parse_reply('{"title":" 买票 ","due":"2026-11-13","notes":"比价"}') == {"title": "买票", "due": "2026-11-13", "notes": "比价"}
    assert parse_reply('```json\n{"title":"买票"}\n```') == {"title": "买票"}
    assert parse_reply('<think>{"title":"wrong"} hmm</think>\nSure: {"title":"buy milk"}') == {"title": "buy milk"}
    assert parse_reply('{"title":"买票","due":"下周五"}') == {"title": "买票"}
    assert parse_reply('{"title":""}') is None
    assert parse_reply("好的") is None
    assert extract_json("no json here") is None


def test_looks_like_reschedule():
    for text in ["今天的全部推到明天早上10点", "防风裤延期到12月26号", "move shoes to friday", "postpone the dentist", "push back laundry"]:
        assert looks_like_reschedule(text), text
    for text in ["下周五前买票", "买牛奶", "buy milk tomorrow", "回看 ArtCraft 进度"]:
        assert not looks_like_reschedule(text), text


TASKS = [
    {"id": "a", "title": "新鞋", "due": "2026-11-10", "status": "needsAction"},
    {"id": "b", "title": "防风裤", "due": "", "status": "needsAction"},
]


def test_parse_changes():
    assert parse_changes('{"changes":[{"n":1,"due":"2026-11-11"},{"n":2,"due":"2026-12-26"}]}', TASKS) == [
        {"id": "a", "title": "新鞋", "oldDue": "2026-11-10", "due": "2026-11-11"},
        {"id": "b", "title": "防风裤", "oldDue": "", "due": "2026-12-26"},
    ]
    assert parse_changes('```json\n{"changes":[]}\n```', TASKS) == []
    for bad in ["好的", '{"title":"x"}', '{"changes":"x"}', '{"changes":[{"n":3,"due":"2026-11-11"}]}',
                '{"changes":[{"n":true,"due":"2026-11-11"}]}', '{"changes":[{"n":1,"due":"明天"}]}',
                '{"changes":[{"n":1}]}', '{"changes":[{"n":1,"due":"2026-11-11"},{"n":1,"due":"2026-11-12"}]}']:
        assert parse_changes(bad, TASKS) is None, bad


def test_plan_reschedule_errors():
    assert raises(ModelUnavailable, lambda: plan_reschedule("推到明天", "2026-11-10", TASKS, None))
    assert raises(ModelUnavailable, lambda: plan_reschedule("推到明天", "2026-11-10", TASKS, lambda prompt: "好的"))

    def offline(prompt):
        raise ModelUnavailable("offline")

    assert raises(ModelUnavailable, lambda: plan_reschedule("推到明天", "2026-11-10", TASKS, offline))


def test_understand_never_loses_text():
    today = "2026-11-03"
    assert understand("buy milk tomorrow", today, None) == ({"title": "buy milk tomorrow"}, True)

    def offline(prompt):
        raise ModelUnavailable("offline")

    assert understand("buy milk tomorrow", today, offline) == ({"title": "buy milk tomorrow"}, False)
    assert understand("buy milk tomorrow", today, lambda prompt: "sure!") == ({"title": "buy milk tomorrow"}, False)
    seen = []

    def model(prompt):
        seen.append(prompt)
        return '{"title":"buy milk","due":"2026-11-04"}'

    assert understand("buy milk tomorrow", today, model) == ({"title": "buy milk", "due": "2026-11-04"}, True)
    assert "Today is 2026-11-03 (Tuesday)." in seen[0]
    assert understand("buy milk", today, model) == ({"title": "buy milk"}, True) and len(seen) == 1


# ---------- stores ----------

def test_local_store():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "tasks.json")
        store = LocalStore(path)
        assert store.list_tasks() == []
        created = store.create({"title": "买票", "due": "2026-11-20", "notes": "比价"})
        assert created["status"] == "needsAction" and created["due"] == "2026-11-20"
        done = store.update(created["id"], status="completed")
        assert done["status"] == "completed" and done["completedAt"]
        reopened = store.update(created["id"], status="needsAction", due="2026-11-21")
        assert reopened["completedAt"] == "" and reopened["due"] == "2026-11-21"
        assert [task["title"] for task in LocalStore(path).list_tasks()] == ["买票"]
        assert raises(RuntimeError, lambda: store.update("nope", status="completed"))


def test_local_store_refuses_to_overwrite_damaged_file():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "tasks.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write('{"tasks": [ broken')
        store = LocalStore(path)
        assert raises(RuntimeError, store.list_tasks)
        assert raises(RuntimeError, lambda: store.create({"title": "x"}))
        with open(path, encoding="utf-8") as f:
            assert f.read() == '{"tasks": [ broken'


def test_google_mapping():
    item = {"id": "g1", "title": " 交杂费 ", "notes": "n", "due": "2026-11-23T00:00:00.000Z", "status": "completed",
            "completed": "2026-11-03T08:03:44.922Z"}
    assert from_google(item) == {"id": "g1", "title": "交杂费", "notes": "n", "due": "2026-11-23", "status": "completed",
                                 "completedAt": "2026-11-03T08:03:44.922Z"}
    assert from_google({"id": "g2", "title": "x"})["due"] == ""
    assert google_body(status="completed") == {"status": "completed"}
    assert google_body(status="needsAction") == {"status": "needsAction", "completed": None}
    assert google_body(due="2026-12-01") == {"due": "2026-12-01T00:00:00.000Z"}


class FakeGoogleTasks:
    """Stands in for the googleapiclient tasks() resource: two pages, records insert/patch calls."""

    def __init__(self):
        self.calls = []

    def list(self, **kwargs):
        page = {None: {"items": [{"id": "1", "title": "a"}], "nextPageToken": "p2"},
                "p2": {"items": [{"id": "2", "title": "b"}, {"id": "3", "title": "  "}]}}[kwargs["pageToken"]]
        return FakeRequest(page)

    def insert(self, tasklist, body):
        self.calls.append(("insert", body))
        return FakeRequest({"id": "new", **body})

    def patch(self, tasklist, task, body):
        self.calls.append(("patch", task, body))
        return FakeRequest({"id": task, "title": "x", **body})


class FakeRequest:
    def __init__(self, reply):
        self._reply = reply

    def execute(self):
        return self._reply


class FakeService:
    def __init__(self, tasks):
        self._tasks = tasks

    def tasks(self):
        return self._tasks


def test_google_store_with_fake_service():
    fake = FakeGoogleTasks()
    store = GoogleTasksStore("unused.json")
    store._service = FakeService(fake)
    assert [task["id"] for task in store.list_tasks()] == ["1", "2"]
    store.create({"title": "买票", "due": "2026-11-20"})
    store.update("1", status="needsAction")
    assert fake.calls == [
        ("insert", {"title": "买票", "due": "2026-11-20T00:00:00.000Z"}),
        ("patch", "1", {"status": "needsAction", "completed": None}),
    ]


def test_google_store_without_login_explains_itself():
    store = GoogleTasksStore("")
    try:
        store.list_tasks()
    except RuntimeError as err:
        assert "Google" in str(err)
    else:
        raise AssertionError("listing without a token should fail with a readable message")


# ---------- settings ----------

def test_key_encryption_round_trip():
    stored = config.encrypt_key("sk-test-1234")
    assert "sk-test" not in stored
    assert config.decrypt_key(stored) == "sk-test-1234"
    assert config.decrypt_key("") == ""


def test_settings_defaults_and_damage():
    loaded = config.load()
    assert loaded["backend"] == "local" and loaded["ai"]["preset"] == "none" and loaded["language"] in ("zh", "en")
    with open(config.SETTINGS_PATH, "w", encoding="utf-8") as f:
        f.write("[1]")
    try:
        assert raises(ValueError, config.load)
    finally:
        os.remove(config.SETTINGS_PATH)


# ---------- model providers against a local stub server ----------

class Stub(BaseHTTPRequestHandler):
    """Replies with whatever the current test put in Stub.reply = (status, body dict)."""
    reply = (200, {})
    requests = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        headers = {name.lower(): value for name, value in self.headers.items()}
        Stub.requests.append({"path": self.path, "headers": headers, "body": json.loads(self.rfile.read(length))})
        status, body = Stub.reply
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def with_stub(action):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        action(f"http://127.0.0.1:{server.server_address[1]}")
    finally:
        server.shutdown()
        server.server_close()


def test_openai_compatible():
    def run(url):
        ask = openai_compatible(url + "/v1/", "demo-model", "sk-abc")
        Stub.requests.clear()
        Stub.reply = (200, {"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]})
        assert ask("hi") == "OK"
        sent = Stub.requests[0]
        assert sent["path"] == "/v1/chat/completions"
        assert sent["headers"]["authorization"] == "Bearer sk-abc"
        assert sent["body"] == {"model": "demo-model", "messages": [{"role": "user", "content": "hi"}]}

        Stub.reply = (200, {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
        try:
            ask("hi")
        except ModelUnavailable as err:
            assert "length" in str(err)
        else:
            raise AssertionError("empty reply should be an error")

        Stub.reply = (401, {"error": {"message": "bad key"}})
        assert raises(ModelUnavailable, lambda: ask("hi"))
        Stub.reply = (500, {"error": "boom"})
        assert raises(ModelUnavailable, lambda: ask("hi"))
        Stub.reply = (200, {"unexpected": True})
        assert raises(ModelUnavailable, lambda: ask("hi"))

        no_key = openai_compatible(url + "/v1", "local", "")
        Stub.requests.clear()
        Stub.reply = (200, {"choices": [{"message": {"content": "OK"}}]})
        no_key("hi")
        assert "authorization" not in Stub.requests[0]["headers"]

    with_stub(run)
    assert raises(ModelUnavailable, lambda: openai_compatible("http://127.0.0.1:9/v1", "m", "")("hi"))
    assert raises(ModelUnavailable, lambda: openai_compatible("", "m", ""))
    assert raises(ModelUnavailable, lambda: openai_compatible("http://x", "", ""))


def test_anthropic_provider():
    def run(url):
        ask = anthropic_model("claude-haiku-5-5", "sk-ant-test", url)
        Stub.requests.clear()
        Stub.reply = (200, {
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": "OK"}],
            "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
        })
        assert ask("hi") == "OK"
        sent = Stub.requests[0]
        # SDK versions differ in which header carries the key.
        assert sent["path"] == "/v1/messages"
        assert "sk-ant-test" in (sent["headers"].get("x-api-key", ""), sent["headers"].get("authorization", "").removeprefix("Bearer "))
        assert sent["body"]["model"] == "claude-haiku-5-5" and sent["body"]["messages"] == [{"role": "user", "content": "hi"}]

        Stub.reply = (200, {**Stub.reply[1], "content": [], "stop_reason": "refusal"})
        assert raises(ModelUnavailable, lambda: ask("hi"))
        Stub.reply = (401, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}})
        try:
            ask("hi")
        except ModelUnavailable as err:
            assert "API key" in str(err)
        else:
            raise AssertionError("401 should be reported as a bad key")

    with_stub(run)


def test_make_model():
    assert make_model("none", "", "", "") is None
    assert make_model("unknown-id", "", "", "") is None
    assert callable(make_model("ollama", "http://localhost:11434/v1", "qwen3", ""))
    assert all(set(preset) == {"id", "provider", "label", "base_url", "model", "key"} for preset in ai.PRESETS)


# ---------- the UI API ----------

class FakeStore:
    """In-memory store; update() fails for the id in fail_on."""

    def __init__(self):
        self.tasks = [dict(task) for task in TASKS] + [{"id": "c", "title": "做完的", "due": "", "status": "completed"}]
        self.calls = []
        self.fail_on = ""

    def list_tasks(self):
        return [dict(task) for task in self.tasks]

    def create(self, task):
        self.calls.append(("create", task))
        return task

    def update(self, task_id, status=None, due=None):
        if task_id == self.fail_on:
            raise RuntimeError("offline")
        self.calls.append(("update", task_id, status, due))
        return {}

    def close(self):
        pass


def new_api():
    import taskling

    taskling.log = lambda message: None
    api = taskling.Api(False)
    i18n.set_language("en")  # Api picks the Windows display language; assertions below match English messages
    return api


def test_reschedule_flow():
    import taskling

    plan = [{"id": "a", "title": "新鞋", "oldDue": "2026-11-10", "due": "2026-11-11"},
            {"id": "b", "title": "防风裤", "oldDue": "", "due": "2026-12-26"}]
    seen = []
    real_plan = taskling.plan_reschedule

    def fake_plan(text, today, open_tasks, ask):
        seen.extend(task["id"] for task in open_tasks)
        return plan

    taskling.plan_reschedule = fake_plan
    try:
        api = new_api()
        api._store, api._ask = FakeStore(), lambda prompt: ""

        reply = api.add("今天的推到明天")
        assert reply["ok"] and reply["preview"] == plan and seen == ["a", "b"] and api._store.calls == []
        api.cancel_reschedule()
        assert api.confirm_reschedule() == {"ok": True, "done": 0}

        api.add("今天的推到明天")
        assert api.confirm_reschedule() == {"ok": True, "done": 2}
        assert api._store.calls == [("update", "a", None, "2026-11-11"), ("update", "b", None, "2026-12-26")]

        api._store.calls.clear()
        api._store.fail_on = "b"
        api.add("今天的推到明天")
        reply = api.confirm_reschedule()
        assert not reply["ok"] and "first 1" in reply["error"] and api._store.calls == [("update", "a", None, "2026-11-11")]

        # Without AI, a reschedule-looking sentence is simply added as a task.
        api._ask = None
        api._store.calls.clear()
        reply = api.add("move shoes to friday")
        assert reply["ok"] and api._store.calls == [("create", {"title": "move shoes to friday"})]
    finally:
        taskling.plan_reschedule = real_plan


def test_settings_never_leak_keys():
    api = new_api()
    api._store = FakeStore()
    form = {"language": "en", "backend": "local", "preset": "deepseek", "baseUrl": "https://api.deepseek.com/v1",
            "model": "deepseek-v4-flash", "apiKey": "sk-secret-9876"}
    reply = api.save_settings(form)
    assert reply["ok"], reply
    shown = json.dumps(api.get_settings())
    assert "sk-secret" not in shown and api.get_settings()["keyHints"] == {"deepseek": "9876"}
    with open(config.SETTINGS_PATH, encoding="utf-8") as f:
        assert "sk-secret" not in f.read()
    assert api._saved_key("deepseek") == "sk-secret-9876"
    # Another preset never receives DeepSeek's key.
    assert api._form_ai({**form, "preset": "openai", "apiKey": ""})[1] == ""
    # A blank key field keeps the saved key.
    assert api.save_settings({**form, "apiKey": ""})["ok"] and api._saved_key("deepseek") == "sk-secret-9876"
    assert api.save_settings({**form, "apiKey": "", "clearKey": True})["ok"] and api._saved_key("deepseek") == ""
    os.remove(config.SETTINGS_PATH)


def test_ai_off_settings_test():
    api = new_api()
    assert api.test_ai({"preset": "none"}) == {"ok": True, "reply": "", "seconds": 0}


if __name__ == "__main__":
    import shutil

    try:
        for name, test in list(globals().items()):
            if name.startswith("test_") and callable(test):
                test()
                print("pass", name)
    finally:
        shutil.rmtree(HOME, ignore_errors=True)  # the temporary TASKLING_HOME created above
