"""Checks for mm_web. Run: python3 tests/test_web_app.py"""
import http.client
import json
import threading


from web_support import fixture, run_all
from mm_web import app, channel, tailscale


class FakeChannel:
    def __init__(self):
        self.commands, self.mode, self.fresh_calls = [], "ok", []

    def status(self, fresh=False):
        self._raise()
        self.fresh_calls.append(fresh)
        return {"service": "active", "game": {"running": True}, "modes": {}, "values": {}}

    def command(self, text):
        self._raise()
        self.commands.append(text)
        return "water: 10 -> 1000\n"

    def _raise(self):
        if self.mode == "oserror":
            raise OSError("channel broke")
        if self.mode == "boom":
            raise RuntimeError("secret internal detail")
        if self.mode == "down":
            raise channel.ServiceDown("down")
        if self.mode == "timeout":
            raise channel.ServiceTimeout("slow")


@fixture
def served(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>mm</title>")
    (tmp_path / "assets" / "a.js").write_text("console.log(1)")
    fake = FakeChannel()
    server = app.make_server("127.0.0.1", 0, fake, str(tmp_path),
                             policy=tailscale.PeerPolicy(allow_loopback=True, logins=()),
                             allowed_hosts={"127.0.0.1", "localhost"})
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server, fake
    server.shutdown()
    server.server_close()


def call(server, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
    conn.request(method, path, body=body, headers=headers or {})
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    return resp, data


def post(server, payload, headers=None):
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    return call(server, "POST", "/api/command", json.dumps(payload), h)


def test_status_is_json_and_not_cacheable(served):
    server, _ = served
    resp, data = call(server, "GET", "/api/status")
    assert resp.status == 200 and json.loads(data)["service"] == "active"
    assert resp.getheader("Cache-Control") == "no-store"
    assert resp.getheader("Content-Type").startswith("application/json")


def test_reload_asks_the_channel_for_a_fresh_status(served):
    server, fake = served
    assert call(server, "GET", "/api/status")[0].status == 200
    assert call(server, "GET", "/api/status?fresh=1")[0].status == 200
    assert call(server, "GET", "/api/status?fresh=0")[0].status == 200
    assert call(server, "GET", "/api/status?fresh=yes&x=1")[0].status == 200
    assert fake.fresh_calls == [False, True, False, False]


def test_a_valid_command_reaches_the_channel(served):
    server, fake = served
    resp, data = post(server, {"tokens": ["water", "scrap=500"]})
    assert resp.status == 200
    assert json.loads(data) == {"ok": True, "result": "water: 10 -> 1000"}
    assert fake.commands == ["water scrap=500"]


def test_an_invalid_command_never_reaches_the_channel(served):
    server, fake = served
    for payload in ({"tokens": ["rm"]}, {"tokens": []}, {"tokens": "water"}, {"nope": 1}, [1]):
        resp, data = post(server, payload)
        assert resp.status == 400, payload
        assert json.loads(data)["ok"] is False
    assert fake.commands == []


def test_bad_json_and_wrong_content_type_and_big_bodies(served):
    server, fake = served
    assert call(server, "POST", "/api/command", "{", {"Content-Type": "application/json"})[0].status == 400
    assert call(server, "POST", "/api/command", "{}", {"Content-Type": "text/plain"})[0].status == 415
    big = json.dumps({"tokens": ["water"], "pad": "x" * 10000})
    resp, _ = call(server, "POST", "/api/command", big, {"Content-Type": "application/json"})
    assert resp.status == 413 and resp.getheader("Connection") == "close"
    assert fake.commands == []


def test_a_foreign_origin_or_host_is_refused(served):
    server, fake = served
    resp, _ = post(server, {"tokens": ["water"]}, {"Origin": "http://evil.example"})
    assert resp.status == 403
    resp, _ = call(server, "GET", "/api/status", headers={"Host": "evil.example"})
    assert resp.status == 403
    resp, _ = post(server, {"tokens": ["water"]}, {"Origin": "http://127.0.0.1"})
    assert resp.status == 200
    assert fake.commands == ["water"]


def test_a_peer_outside_the_tailnet_is_refused(tmp_path):
    fake = FakeChannel()
    server = app.make_server("127.0.0.1", 0, fake, str(tmp_path),
                             policy=tailscale.PeerPolicy(allow_loopback=False, logins=()),
                             allowed_hosts={"127.0.0.1"})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        resp, _ = call(server, "GET", "/api/status")
        assert resp.status == 403
    finally:
        server.shutdown()
        server.server_close()


def test_service_problems_become_clear_status_codes(served):
    server, fake = served
    fake.mode = "down"
    assert call(server, "GET", "/api/status")[0].status == 503
    assert post(server, {"tokens": ["water"]})[0].status == 503
    fake.mode = "timeout"
    assert call(server, "GET", "/api/status")[0].status == 504


def test_unexpected_failures_never_leak_details(served):
    server, fake = served
    fake.mode = "oserror"
    resp, data = call(server, "GET", "/api/status")
    assert resp.status == 503 and json.loads(data)["error"] == "channel-error"
    fake.mode = "boom"
    resp, data = call(server, "GET", "/api/status")
    assert resp.status == 500 and json.loads(data) == {"ok": False, "error": "internal-error"}
    assert b"secret" not in data and b"Traceback" not in data
    resp, data = post(server, {"tokens": ["water"]})
    assert resp.status == 500 and b"secret" not in data


def test_static_files_and_the_single_page_fallback(served):
    server, _ = served
    resp, data = call(server, "GET", "/")
    assert resp.status == 200 and b"<title>mm</title>" in data
    assert resp.getheader("Content-Type").startswith("text/html")
    resp, data = call(server, "GET", "/assets/a.js")
    assert resp.status == 200 and resp.getheader("Content-Type").startswith("text/javascript")
    resp, data = call(server, "GET", "/some/route")
    assert resp.status == 200 and b"<title>mm</title>" in data
    assert call(server, "GET", "/missing.js")[0].status == 404       # a file-looking path is a real 404


def test_paths_cannot_leave_the_static_directory(served):
    server, _ = served
    for path in ("/../pyproject.toml", "/%2e%2e/pyproject.toml", "/assets/../../x", "/%2e%2e%2f%2e%2e%2fetc/passwd"):
        resp, data = call(server, "GET", path)
        assert resp.status in (400, 403, 404) or b"<title>mm</title>" in data, path
        assert b"root:" not in data


def test_security_headers_and_methods(served):
    server, _ = served
    resp, _ = call(server, "GET", "/")
    assert resp.getheader("X-Content-Type-Options") == "nosniff"
    assert "default-src 'self'" in resp.getheader("Content-Security-Policy")
    assert resp.getheader("Referrer-Policy") == "no-referrer"
    assert call(server, "PUT", "/api/command")[0].status == 405
    assert call(server, "DELETE", "/")[0].status == 405
    assert call(server, "GET", "/api/nothing")[0].status == 404
    resp, data = call(server, "GET", "/api/health")
    assert resp.status == 200 and json.loads(data) == {"ok": True}


if __name__ == "__main__":
    run_all(globals(), "WEB_APP_OK")
