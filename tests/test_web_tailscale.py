"""Checks for mm_web. Run: python3 tests/test_web_tailscale.py"""
import json


from web_support import raises, run_all
from mm_web import tailscale


class Done:
    def __init__(self, out="", code=0):
        self.stdout, self.returncode = out, code


def runner(table):
    def run(args, **_):
        key = " ".join(args)
        if key not in table:
            raise FileNotFoundError(args[0])
        return table[key]
    return run


def test_tailnet_addresses_are_recognised():
    for ip in ("100.101.102.103", "100.64.0.1", "100.127.255.255", "fd7a:115c:a1e0::1"):
        assert tailscale.is_tailnet_ip(ip), ip
    for ip in ("100.128.0.1", "100.63.255.255", "192.168.1.5", "10.0.0.1", "8.8.8.8", "127.0.0.1", "::1", "junk", ""):
        assert not tailscale.is_tailnet_ip(ip), ip


def test_loopback_is_a_separate_check():
    assert tailscale.is_loopback("127.0.0.1") and tailscale.is_loopback("::1")
    assert not tailscale.is_loopback("100.101.102.103")


def test_bind_address_comes_from_tailscale_ip():
    run = runner({"tailscale ip -4": Done("100.101.102.103\n")})
    assert tailscale.find_bind_ip(run) == "100.101.102.103"


def test_bind_refuses_a_non_tailnet_answer_or_a_missing_tailscale():
    with raises(tailscale.TailscaleError):
        tailscale.find_bind_ip(runner({"tailscale ip -4": Done("192.168.1.5\n")}))
    with raises(tailscale.TailscaleError):
        tailscale.find_bind_ip(runner({"tailscale ip -4": Done("", 1)}))
    with raises(tailscale.TailscaleError):
        tailscale.find_bind_ip(runner({}))


def test_whois_returns_the_login_name_or_none():
    payload = json.dumps({"UserProfile": {"LoginName": "me@example.com"}})
    run = runner({"tailscale whois --json 100.80.1.2": Done(payload)})
    assert tailscale.whois_login("100.80.1.2", run) == "me@example.com"
    assert tailscale.whois_login("100.80.1.3", run) is None
    assert tailscale.whois_login("100.80.1.2", runner({"tailscale whois --json 100.80.1.2": Done("not json")})) is None
    assert tailscale.whois_login("100.80.1.2", runner({"tailscale whois --json 100.80.1.2": Done("", 1)})) is None


def test_own_dns_name_has_no_trailing_dot():
    status = json.dumps({"Self": {"DNSName": "host.tail1234.ts.net."}})
    assert tailscale.own_dns_name(runner({"tailscale status --json": Done(status)})) == "host.tail1234.ts.net"
    assert tailscale.own_dns_name(runner({})) is None


def test_peer_policy():
    allow = tailscale.PeerPolicy(allow_loopback=False, logins=())
    assert allow.permits("100.80.1.2", lambda ip: None)
    assert not allow.permits("192.168.1.5", lambda ip: None)
    assert not allow.permits("127.0.0.1", lambda ip: None)
    local = tailscale.PeerPolicy(allow_loopback=True, logins=())
    assert local.permits("127.0.0.1", lambda ip: None)
    only_me = tailscale.PeerPolicy(allow_loopback=False, logins=("me@example.com",))
    assert only_me.permits("100.80.1.2", lambda ip: "me@example.com")
    assert not only_me.permits("100.80.1.2", lambda ip: "other@example.com")
    assert not only_me.permits("100.80.1.2", lambda ip: None)


if __name__ == "__main__":
    run_all(globals(), "WEB_TAILSCALE_OK")
