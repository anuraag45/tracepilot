from datetime import datetime
from io import BytesIO
import json
from urllib.error import HTTPError

import pytest

from research.experiments import smoke
from research.gemini import Gemini, MODEL, PACIFIC, ProviderError
from research.ranking import validate_response


def configuration():
    return {"LLM_PROVIDER": "gemini", "LLM_MODEL": MODEL, "LLM_API_KEY": "fixture-key",
            "LLM_BUDGET_USD": "0", "GEMINI_FREE_TIER_ONLY": "true",
            "GEMINI_REQUESTS_PER_MINUTE": "3", "GEMINI_REQUESTS_PER_DAY": "2"}


class Clock:
    now = 100_000

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Fixture:
    def __init__(self, service="api"):
        self.calls = []
        self.limited = False
        self.service = service

    def open(self, request, timeout):
        self.calls.append(request)
        if self.limited:
            raise HTTPError(request.full_url, 429, "fixture", {"Retry-After": "90"}, BytesIO())
        if request.data is None:
            return BytesIO(b'{"supportedGenerationMethods":["generateContent"]}')
        value = {"ranking": [{"service": self.service, "confidence": 0.6, "reason": "Metric shifted",
                              "evidence_refs": [f"E-{self.service}-1"]}]}
        return BytesIO(json.dumps({
            "candidates": [{"content": {"parts": [{"text": json.dumps(value)}]}}],
            "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8},
        }).encode())


def test_structured_smoke_uses_one_metered_request_and_reuses_proof(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    clock, fixture = Clock(), Fixture("gateway")
    client = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep,
                    opener=fixture, run_id="smoke")
    smoke(client, tmp_path)
    smoke(client, tmp_path)
    assert len(fixture.calls) == client.usage()["generation_requests"] == 1
    assert fixture.calls[0].data is not None


def test_free_tier_guard(tmp_path):
    config = configuration()
    config["GEMINI_FREE_TIER_ONLY"] = "false"
    with pytest.raises(ProviderError, match="free_tier_project_unconfirmed"):
        Gemini(tmp_path / "quota", config)


def test_fixture_generation_throttle_and_daily_resumption(tmp_path):
    clock, fixture = Clock(), Fixture()
    path = tmp_path / "quota"
    client = Gemini(path, configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    client.available()
    result = client.generate([{"service": "api", "evidence": [{"id": "E-api-1"}]}])
    assert validate_response(result.text, ["api"], {"api": {"E-api-1"}}).fallback is None
    assert result.input_tokens == 12
    resumed = Gemini(path, configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    resumed.generate([])
    assert clock.now == 100_020
    with pytest.raises(ProviderError, match="local_daily_quota"):
        resumed.generate([])
    assert len(fixture.calls) == 3
    assert "responseJsonSchema" in json.loads(fixture.calls[1].data)["generationConfig"]


def test_provider_cooldown_survives_restart(tmp_path):
    clock, fixture = Clock(), Fixture()
    fixture.limited = True
    client = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    with pytest.raises(ProviderError, match="provider_quota_paused"):
        client.generate([])
    resumed = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    with pytest.raises(ProviderError, match="provider_quota_paused"):
        resumed.generate([])
    assert len(fixture.calls) == 1


def test_tpm_and_run_counters_persist(tmp_path):
    clock, fixture = Clock(), Fixture()
    config = configuration()
    config.update(GEMINI_TOKENS_PER_MINUTE="900", GEMINI_REQUESTS_PER_DAY="5")
    client = Gemini(tmp_path / "quota", config, clock=clock, sleep=clock.sleep,
                    opener=fixture, run_id="dev")
    first = client.reserve(600)
    client.record(first, "ok", {"promptTokenCount": 12, "candidatesTokenCount": 8})
    second = client.reserve(600)
    assert clock.now == 100_060
    client.record(second, "gemini_http_503")
    resumed = Gemini(tmp_path / "quota", config, clock=clock, sleep=clock.sleep,
                     opener=fixture, run_id="dev")
    assert resumed.usage() == {"generation_requests": 2, "requests_with_token_usage": 1,
                               "input_tokens": 12, "output_tokens": 8, "total_tokens": None,
                               "requests_with_total_token_usage": 0}
    with pytest.raises(ProviderError, match="exceeds_tpm"):
        resumed.reserve(901)


def test_provider_payload_contains_distinct_seed(tmp_path):
    clock, fixture = Clock(), Fixture()
    client = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep, opener=fixture)
    client.generate([], seed=42)
    client.generate([], seed=137)
    seeds = [json.loads(request.data)["generationConfig"]["seed"] for request in fixture.calls]
    assert seeds == [42, 137]


def test_zero_quota_fails_before_any_request(tmp_path):
    config = configuration()
    config["GEMINI_TOKENS_PER_MINUTE"] = "0"
    with pytest.raises(ProviderError, match="local_quota_zero"):
        Gemini(tmp_path / "quota", config, opener=Fixture())


@pytest.mark.parametrize("month,day", [(1, 12), (7, 12)])
def test_daily_reset_at_pacific_midnight_keeps_failed_attempts(tmp_path, month, day):
    clock = Clock()
    clock.now = datetime(2027, month, day, 23, 59, 0, tzinfo=PACIFIC).timestamp()
    client = Gemini(tmp_path / "quota", configuration(), clock=clock, sleep=clock.sleep)
    first = client.reserve(100)
    client.record(first, "gemini_http_503")
    second = client.reserve(100)
    client.record(second, "ok")
    with pytest.raises(ProviderError, match="local_daily_quota"):
        client.reserve(100)
    clock.now = datetime(2027, month, day + 1, 0, 0, 0, tzinfo=PACIFIC).timestamp()
    client.reserve(100)
    assert client.usage()["generation_requests"] == 3


def test_limit_above_safety_margin_fails(tmp_path):
    config = configuration()
    config["GEMINI_REQUESTS_PER_DAY"] = "451"
    with pytest.raises(ProviderError, match="exceeds_safety_cap"):
        Gemini(tmp_path / "quota", config)


def test_rotation_requires_process_key(monkeypatch, tmp_path):
    from scripts import rotation_gate

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="LLM_API_KEY"):
        rotation_gate.main()


def test_rotation_preserves_process_key(monkeypatch):
    from scripts import rotation_gate
    import os

    def check_environment(*args, **kwargs):
        assert os.environ.get("LLM_API_KEY") == "fixture-key"
        raise SystemExit("checked before transport")

    monkeypatch.setenv("LLM_API_KEY", "fixture-key")
    monkeypatch.setattr(rotation_gate, "Gemini", check_environment)
    with pytest.raises(SystemExit, match="checked before transport"):
        rotation_gate.main()
