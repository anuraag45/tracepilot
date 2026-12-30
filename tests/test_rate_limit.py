import ipaddress
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from app.api import config, main
from tests import test_api

client = test_api.client
PROXIES = (ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("fd00::/8"))


def request(peer, forwarded=None):
    headers = {} if forwarded is None else {"x-forwarded-for": forwarded}
    return SimpleNamespace(client=SimpleNamespace(host=peer) if peer else None, headers=headers)


@pytest.fixture()
def trusting(monkeypatch):
    monkeypatch.setattr(main, "TRUSTED_PROXY_CIDRS", PROXIES)


class Recording:
    def __init__(self):
        self.keys = []

    def ping(self):
        return True

    def eval(self, script, count, key):
        self.keys.append(key)
        return self.keys.count(key)


def post_keys(monkeypatch, peer, headers_list):
    recorder = Recording()
    monkeypatch.setattr(main, "redis", recorder)
    with TestClient(main.app, client=(peer, 5000)) as test:
        for headers in headers_list:
            test.post("/cases", content=b"x", headers={"Content-Type": "application/zip", **headers})
    return [key.split(":")[2] for key in recorder.keys]


def test_default_config_trusts_nothing():
    assert config.TRUSTED_PROXY_CIDRS == ()
    assert main.client_ip(request("10.1.2.3", "8.8.8.8")) == "10.1.2.3"


def test_invalid_cidr_raises():
    with pytest.raises(RuntimeError):
        config.trusted_proxies("10.0.0.0/8, not-a-cidr")
    assert config.trusted_proxies(" 10.0.0.0/8 , ,fd00::/8") == PROXIES


def test_untrusted_peer_xff_is_ignored(trusting):
    assert main.client_ip(request("203.0.113.9", "198.51.100.1")) == "203.0.113.9"


def test_trusted_peer_uses_forwarded_client(trusting):
    assert main.client_ip(request("10.0.0.2", "198.51.100.1")) == "198.51.100.1"


def test_trusted_peer_without_or_with_invalid_xff_falls_back_to_peer(trusting):
    assert main.client_ip(request("10.0.0.2")) == "10.0.0.2"
    assert main.client_ip(request("10.0.0.2", "garbage")) == "10.0.0.2"
    assert main.client_ip(request("10.0.0.2", "198.51.100.1, garbage")) == "10.0.0.2"
    assert main.client_ip(request("10.0.0.2", "198.51.100.1," + "1" * 2000)) == "10.0.0.2"


def test_spoofed_leftmost_entry_is_skipped(trusting):
    chain = "1.2.3.4, 198.51.100.7, 10.0.0.9"
    assert main.client_ip(request("10.0.0.2", chain)) == "198.51.100.7"


def test_missing_client_is_unknown(trusting):
    assert main.client_ip(request(None)) == "unknown"


def test_ipv6_collapses_to_64(trusting):
    first = main.client_ip(request("2001:db8:1:2::1"))
    second = main.client_ip(request("2001:db8:1:2:ffff::9"))
    other = main.client_ip(request("2001:db8:1:3::1"))
    assert first == second == "2001:db8:1:2::/64" and other != first
    assert main.client_ip(request("fd00::1", "2001:db8:5:6::1, 2001:db8:5:6::2")) == "2001:db8:5:6::/64"


def test_buckets_are_per_forwarded_client(client, trusting, monkeypatch):
    keys = post_keys(monkeypatch, "10.0.0.2", [{"X-Forwarded-For": "198.51.100.1"},
                                              {"X-Forwarded-For": "198.51.100.2"},
                                              {"X-Forwarded-For": "198.51.100.1"}])
    assert keys == ["198.51.100.1", "198.51.100.2", "198.51.100.1"]


def test_spoofed_header_from_untrusted_peer_cannot_change_bucket(client, trusting, monkeypatch):
    keys = post_keys(monkeypatch, "203.0.113.9", [{"X-Forwarded-For": "198.51.100.1"},
                                                 {"X-Forwarded-For": "198.51.100.2"}])
    assert keys == ["203.0.113.9", "203.0.113.9"]


def test_ipv4_mapped_peer_matches_ipv4_cidr_and_buckets_as_ipv4(trusting):
    assert main.client_ip(request("::ffff:10.0.0.2", "203.0.113.9")) == "203.0.113.9"
    assert main.client_ip(request("::ffff:203.0.113.9")) == "203.0.113.9"
    assert main.client_ip(request("::ffff:203.0.113.9")) != main.client_ip(request("::ffff:203.0.113.10"))


def test_ipv4_mapped_forwarded_entries_are_normalized(trusting):
    assert main.client_ip(request("10.0.0.2", "::ffff:198.51.100.7")) == "198.51.100.7"
    assert main.client_ip(request("10.0.0.2", "198.51.100.7, ::ffff:10.0.0.3")) == "198.51.100.7"


def test_all_trusted_chain_falls_back_to_peer(trusting):
    assert main.client_ip(request("10.0.0.2", "10.0.0.5, fd00::1, 10.0.0.3")) == "10.0.0.2"
