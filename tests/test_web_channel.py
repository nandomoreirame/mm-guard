"""Checks for mm_web. Run: python3 tests/test_web_channel.py"""
import json
import os
import threading
import time


from web_support import fixture, raises, run_all
from mm_web import channel


class FakeService:
    """Answers the file channel like the mm-guard service: reads fill, writes result."""

    def __init__(self, root, answer, slow=None):
        self.root, self.answer, self.seen = root, answer, []
        self.slow = slow or {}                    # request text -> seconds the service takes
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def loop(self):
        req = os.path.join(self.root, "fill")
        res = os.path.join(self.root, "result")
        while not self.stop.is_set():
            if os.path.exists(req):
                text = open(req).read()
                os.remove(req)
                self.seen.append(text)
                time.sleep(self.slow.get(text, 0))
                with open(res, "w") as f:
                    f.write(self.answer(text, len(self.seen)))
            time.sleep(0.005)

    def close(self):
        self.stop.set()
        self.thread.join(1)


@fixture
def root(tmp_path):
    return str(tmp_path)


def make(root, **kw):
    return channel.Channel(root, poll=0.005, **kw)


def test_request_returns_the_service_answer(root):
    svc = FakeService(root, lambda text, n: f"done: {text}\n").start()
    try:
        assert make(root).command("water health") == "done: water health\n"
        assert svc.seen == ["water health"]
    finally:
        svc.close()


def test_status_is_parsed_and_cached_for_a_short_time(root):
    svc = FakeService(root, lambda text, n: json.dumps({"service": "active", "n": n}) + "\n").start()
    try:
        ch = make(root, status_ttl=5.0)
        first = ch.status()
        assert first["service"] == "active"
        assert ch.status() == first and svc.seen == ["status"]    # the second one came from the cache
        ch2 = make(root, status_ttl=0.0)
        ch2.status(); ch2.status()
        assert svc.seen.count("status") >= 3
    finally:
        svc.close()


def test_an_answer_that_vanishes_before_it_is_read_is_not_an_error(root, tmp_path):
    ch = make(root)
    assert ch._read(str(tmp_path / "missing")) is None           # another client removed the result
    (tmp_path / "there").write_text("ok\n")
    assert ch._read(str(tmp_path / "there")) == "ok\n"


def test_the_channel_waits_again_when_the_result_vanishes_mid_read(root):
    svc = FakeService(root, lambda text, n: f"done {n}\n").start()
    try:
        ch = make(root, timeout=2.0)
        real, calls = ch._read, []

        def flaky(path):
            calls.append(path)
            return None if len(calls) == 1 else real(path)      # the first read finds the file gone
        ch._read = flaky
        out = ch.command("water")
        assert out.startswith("done") and len(calls) >= 2
    finally:
        svc.close()


def test_a_fresh_status_skips_the_cache_and_asks_for_a_scan(root):
    svc = FakeService(root, lambda text, n: json.dumps({"service": "active", "n": n}) + "\n").start()
    try:
        ch = make(root, status_ttl=60.0)
        ch.status()
        again = ch.status(fresh=True)
        assert svc.seen == ["status", "status=fresh"] and again["n"] == 2
        assert ch.status()["n"] == 2                  # the fresh answer is the new cached one
    finally:
        svc.close()


def test_a_fresh_status_may_take_much_longer_than_a_normal_request(root):
    status = lambda text, n: json.dumps({"service": "active", "n": n}) + "\n"
    svc = FakeService(root, status, slow={"status=fresh": 0.4}).start()
    try:
        ch = make(root, timeout=0.1, fresh_timeout=3.0)
        assert ch.status(fresh=True)["service"] == "active"      # a normal request would have timed out
        with raises(channel.ServiceTimeout):
            slow = make(root, timeout=0.1, fresh_timeout=0.1)
            slow.status(fresh=True)
    finally:
        svc.close()


def test_a_normal_status_does_not_wait_behind_a_running_reload(root):
    status = lambda text, n: json.dumps({"service": "active", "n": n}) + "\n"
    svc = FakeService(root, status, slow={"status=fresh": 0.6}).start()
    try:
        ch = make(root, status_ttl=0.0, fresh_timeout=5.0)
        first = ch.status()
        worker = threading.Thread(target=lambda: ch.status(fresh=True))
        worker.start()
        time.sleep(0.15)                          # the reload is now running
        began = time.monotonic()
        during = ch.status()
        assert time.monotonic() - began < 0.2 and during == first     # the last known status, at once
        worker.join(3)
        assert ch.status()["n"] >= 2
    finally:
        svc.close()


def test_a_status_answer_to_a_command_is_retried(root):
    def answer(text, n):
        return json.dumps({"service": "active"}) + "\n" if n == 1 else "water: 10 -> 1000\n"
    svc = FakeService(root, answer).start()
    try:
        assert make(root).command("water") == "water: 10 -> 1000\n"
        assert svc.seen == ["water", "water"]
    finally:
        svc.close()


def test_a_missing_channel_directory_means_the_service_is_down(tmp_path):
    ch = channel.Channel(str(tmp_path / "nope"), poll=0.005)
    with raises(channel.ServiceDown):
        ch.command("water")
    with raises(channel.ServiceDown):
        ch.status()


def test_no_answer_raises_a_timeout_and_removes_the_request(root):
    ch = make(root, timeout=0.1)
    with raises(channel.ServiceTimeout):
        ch.command("water")
    assert not os.path.exists(os.path.join(root, "fill"))


def test_concurrent_requests_are_serialised(root):
    svc = FakeService(root, lambda text, n: f"ok {text}\n").start()
    out = []
    try:
        ch = make(root)
        threads = [threading.Thread(target=lambda i=i: out.append(ch.command(f"scrap={i + 1}"))) for i in range(5)]
        [t.start() for t in threads]
        [t.join(3) for t in threads]
        assert sorted(out) == sorted(f"ok scrap={i + 1}\n" for i in range(5))
    finally:
        svc.close()


if __name__ == "__main__":
    run_all(globals(), "WEB_CHANNEL_OK")
