"""Tailscale helpers: where to listen and which peers may connect.

The service never listens on every interface. It binds the Tailscale address, and every
request must come from a Tailscale address (the 100.64.0.0/10 range, or the Tailscale IPv6
range). Optionally it also asks `tailscale whois` who the peer is.
"""

import ipaddress
import json
import subprocess

_V4 = ipaddress.ip_network("100.64.0.0/10")
_V6 = ipaddress.ip_network("fd7a:115c:a1e0::/48")


class TailscaleError(Exception):
    """Tailscale is missing, stopped, or gave an address outside its range."""


def _run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=5, **kw)


def _addr(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


def is_tailnet_ip(text):
    ip = _addr(text)
    return ip is not None and (ip in _V4 or ip in _V6)


def is_loopback(text):
    ip = _addr(text)
    return ip is not None and ip.is_loopback


def find_bind_ip(run=_run):
    """The IPv4 address Tailscale gave this machine."""
    try:
        done = run(["tailscale", "ip", "-4"])
    except (OSError, subprocess.SubprocessError) as exc:
        raise TailscaleError(f"cannot run tailscale: {exc}") from exc
    if done.returncode != 0:
        raise TailscaleError("tailscale ip failed: is Tailscale running?")
    lines = done.stdout.split()
    ip = lines[0] if lines else ""
    if not is_tailnet_ip(ip):
        raise TailscaleError(f"not a Tailscale address: {ip!r}")
    return ip


def whois_login(ip, run=_run):
    """The login name of the user behind a Tailscale address, or None."""
    try:
        done = run(["tailscale", "whois", "--json", ip])
        if done.returncode != 0:
            return None
        return json.loads(done.stdout).get("UserProfile", {}).get("LoginName") or None
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None


def own_dns_name(run=_run):
    """This machine's MagicDNS name without the trailing dot, or None."""
    try:
        done = run(["tailscale", "status", "--json"])
        if done.returncode != 0:
            return None
        name = json.loads(done.stdout).get("Self", {}).get("DNSName") or ""
        return name.rstrip(".") or None
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None


class PeerPolicy:
    """Which peer addresses may use the panel."""

    def __init__(self, allow_loopback=False, logins=()):
        self.allow_loopback = allow_loopback
        self.logins = tuple(logins)

    def permits(self, ip, whois):
        """True when this peer may connect; `whois(ip)` gives its Tailscale login name."""
        if is_loopback(ip):
            return self.allow_loopback
        if not is_tailnet_ip(ip):
            return False
        return not self.logins or whois(ip) in self.logins
