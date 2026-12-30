"""Checks for the window service client. Run: python3 tests/test_window_client.py"""
import json
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import client, fake

STATUS_JSON = json.dumps({
    "service": "active",
    "game": {"running": True, "pid": 4242},
    "modes": {"god": True, "jump": False, "fury": False, "auto": ["car", "nitro"]},
    "values": {"health": {"value": 800.0, "max": 1000.0}},
    "last_result": "health: 800 -> 1000",
})


class ThreadService:
    """Fake service in a thread answering every request with fixed text."""

    def __init__(self, root, text, delay=0.0):
        self.root = root
        self.text = text
        self.delay = delay
        self.seen = []
        self.stop = threading.Event()

    def start(self):
        worker = threading.Thread(target=self._run)
        worker.start()
        return worker

    def _run(self):
        req = os.path.join(self.root, "fill")
        res = os.path.join(self.root, "result")
        while not self.stop.is_set():
            if os.path.exists(req):
                with open(req) as f:
                    self.seen.append(f.read())
                try:
                    os.remove(req)
                except OSError:
                    pass
                if self.delay:
                    time.sleep(self.delay)
                with open(res, "w") as f:
                    f.write(self.text)
                return
            time.sleep(0.01)


def test_request_roundtrip_is_atomic_and_fresh():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "mm-guard")
        os.makedirs(root)
        open(os.path.join(root, "result"), "w").write("stale")
        svc = ThreadService(root, "nitro: 1.2 -> 4.0\n")
        worker = svc.start()
        try:
            out = client.Client(client.FileTransport(root)).request("nitro", 5)
        finally:
            svc.stop.set()
            worker.join(timeout=10)
        assert out == "nitro: 1.2 -> 4.0\n"
        assert svc.seen == ["nitro"]
        assert not os.path.exists(os.path.join(root, "fill.tmp"))


def test_missing_dir_and_timeout_remove_the_pending_request():
    with tempfile.TemporaryDirectory() as tmp:
        missing = os.path.join(tmp, "no-dir")
        try:
            client.Client(client.FileTransport(missing)).request("all", 1)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("missing dir must raise")
        root = os.path.join(tmp, "mm-guard")
        os.makedirs(root)
        try:
            client.Client(client.FileTransport(root)).request("all", 0.3)
        except TimeoutError:
            pass
        else:
            raise AssertionError("silence must raise")
        assert not os.path.exists(os.path.join(root, "fill"))


def test_status_states_and_closed_game_values():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "mm-guard")
        os.makedirs(root)
        svc = ThreadService(root, STATUS_JSON + "\n")
        worker = svc.start()
        try:
            st = client.Client(client.FileTransport(root)).status()
        finally:
            svc.stop.set()
            worker.join(timeout=10)
        assert st.state == "active"
        assert st.game_running is True and st.pid == 4242
        assert st.modes == {"god": True, "jump": False, "fury": False,
                            "auto": ["car", "nitro"]}
        assert st.values == {"health": {"value": 800.0, "max": 1000.0}}
        assert st.last_result == "health: 800 -> 1000"


def test_status_outdated_and_second_failure_stops():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "mm-guard")
        os.makedirs(root)
        cli = client.Client(client.FileTransport(root))
        svc = ThreadService(root, "status: unknown name (use: all)\n")
        worker = svc.start()
        try:
            assert cli.status().state == "outdated"
        finally:
            svc.stop.set()
            worker.join(timeout=10)
        svc2 = ThreadService(root, '{"nope": true}\n')
        worker2 = svc2.start()
        try:
            assert cli.status().state == "outdated"
        finally:
            svc2.stop.set()
            worker2.join(timeout=10)
        cli.transport = client.FileTransport(os.path.join(tmp, "gone"))
        first = cli.status()
        assert first.state == "outdated"      # first failure keeps the old state
        assert cli.status().state == "stopped"


def test_worker_runs_one_at_a_time_with_urgent_first():
    import threading as th
    calls = []
    release = th.Event()
    started = th.Event()
    done = th.Event()

    def slow():
        started.set()
        release.wait(timeout=10)
        calls.append("slow")
        return "slow"

    def quick(name):
        return lambda: (calls.append(name), name)[1]

    w = client.Worker()
    w.submit(slow, lambda r: calls.append(("cb", r)), kind="status")
    assert started.wait(timeout=10)
    w.submit(quick("status2"), lambda r: calls.append(("cb", r)), kind="status")
    w.submit(quick("cmd"), lambda r: (calls.append(("cb", r)), done.set()),
             urgent=True)
    release.set()
    assert done.wait(timeout=10)
    w.stop()
    assert "status2" not in calls       # second status dropped while one is pending
    assert calls.index("slow") < calls.index("cmd")


def test_service_control_calls_systemctl():
    runner = fake.FakeRunner()
    ctl = client.ServiceControl(runner)
    runner.codes["is-active"] = 0
    assert ctl.is_active() is True
    runner.codes["is-active"] = 3
    assert ctl.is_active() is False
    ctl.restart()
    ctl.stop()
    ctl.start()
    assert runner.calls[-3:] == [
        ["systemctl", "--user", "restart", "mm-guard.service"],
        ["systemctl", "--user", "stop", "mm-guard.service"],
        ["systemctl", "--user", "start", "mm-guard.service"],
    ]


def test_status_carries_the_game_build():
    st = client.Status.from_payload({"game": {
        "running": True, "pid": 4, "build": "5:0000000a", "supported": False}})
    assert st.build == "5:0000000a" and st.supported is False
    closed = client.Status.from_payload({"game": {"running": False}})
    assert closed.build is None and closed.supported is None


def test_fresh_status_asks_the_service_to_scan():
    class Spy:
        def __init__(self):
            self.sent = []

        def request(self, text, timeout):
            self.sent.append(text)
            return json.dumps({"service": "active", "game": {"running": True}})

    spy = Spy()
    cl = client.Client(spy)
    cl.status()
    cl.status(fresh=True)
    assert spy.sent == ["status", "status=fresh"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("CLIENT_OK")
