"""Free-tier Gemini structured generation and shared local quota accounting."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from research.evidence import SYSTEM_PROMPT

MODEL = "gemini-3.5-flash-lite"
BASE = "https://generativelanguage.googleapis.com/v1beta"
SCHEMA = {
    "type": "object", "required": ["ranking"], "properties": {
        "ranking": {"type": "array", "items": {"type": "object", "properties": {
            "service": {"type": "string"}, "confidence": {"type": "number"},
            "evidence_refs": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string"},
        }, "required": ["service", "confidence", "evidence_refs", "reason"]}},
    },
}


class ProviderError(Exception):
    """Only safe, local diagnostic codes are propagated and logged."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Generation:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    model_version: str | None


def private_config(path=Path(".env")):
    names = {"LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BUDGET_USD",
             "GEMINI_FREE_TIER_ONLY", "GEMINI_REQUESTS_PER_MINUTE", "GEMINI_REQUESTS_PER_DAY"}
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if re.match(r"^[A-Z_]+=", line) is None:
                continue
            key, val = line.split("=", 1)
            if key in names:
                values[key] = val.strip().strip("\"'")
    return {key: os.environ.get(key, values.get(key, "")) for key in names}


class Gemini:
    def __init__(self, quota_db, config=None, *, clock=time.time, sleep=time.sleep, opener=None):
        config = private_config() if config is None else config
        if config.get("LLM_PROVIDER") != "gemini" or config.get("LLM_MODEL") != MODEL:
            raise ProviderError("gemini_model_not_configured")
        if config.get("LLM_BUDGET_USD") != "0" or config.get("GEMINI_FREE_TIER_ONLY") != "true":
            raise ProviderError("free_tier_project_unconfirmed")
        self.key = config.get("LLM_API_KEY", "")
        if not self.key:
            raise ProviderError("missing_private_key")
        try:
            self.rpm = int(config.get("GEMINI_REQUESTS_PER_MINUTE") or 3)
            self.rpd = int(config.get("GEMINI_REQUESTS_PER_DAY") or 20)
        except ValueError:
            raise ProviderError("invalid_local_rate_limit") from None
        if not 1 <= self.rpm <= 60 or not 1 <= self.rpd <= 1000:
            raise ProviderError("invalid_local_rate_limit")
        self.path = Path(quota_db)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock, self.sleep = clock, sleep
        self.opener = opener or build_opener(NoRedirect())
        with closing(self.connection()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS attempts (at REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS cooldown (id INTEGER PRIMARY KEY, until REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS attempts_at ON attempts(at)")

    def connection(self):
        return sqlite3.connect(self.path, timeout=15)

    def reserve(self):
        while True:
            now = self.clock()
            with closing(self.connection()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("DELETE FROM attempts WHERE at <= ?", (now - 86400,))
                cooldown = db.execute("SELECT until FROM cooldown WHERE id=1").fetchone()
                if cooldown and cooldown[0] > now:
                    raise ProviderError("provider_quota_paused")
                if db.execute("SELECT count(*) FROM attempts").fetchone()[0] >= self.rpd:
                    raise ProviderError("local_daily_quota")
                last = db.execute("SELECT max(at) FROM attempts").fetchone()[0]
                wait = 0 if last is None else max(0, last + 60 / self.rpm - now)
                if not wait:
                    db.execute("INSERT INTO attempts VALUES (?)", (now,))
                    return
            self.sleep(wait)

    def pause(self, seconds):
        with closing(self.connection()) as db, db:
            db.execute("INSERT INTO cooldown VALUES (1, ?) ON CONFLICT(id) DO UPDATE "
                       "SET until=max(until, excluded.until)", (self.clock() + seconds,))

    def request(self, endpoint, payload=None):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if body is not None and len(body) > 20_000:
            raise ProviderError("prompt_size_limit")
        request = Request(f"{BASE}/models/{MODEL}{endpoint}", data=body, headers={
            "x-goog-api-key": self.key, "Content-Type": "application/json",
        })
        for attempt in range(3):
            if payload is not None:
                self.reserve()
            try:
                with self.opener.open(request, timeout=30) as response:
                    return json.loads(response.read(128 * 1024))
            except HTTPError as exc:
                if exc.code == 429:
                    limit = retry_seconds(exc.headers.get("Retry-After"), self.clock())
                    self.pause(max(60, limit))
                    exc.close()
                    raise ProviderError("provider_quota_paused") from None
                transient = exc.code in {500, 502, 503, 504}
                code = f"gemini_http_{exc.code}"
                exc.close()
            except (URLError, TimeoutError):
                transient, code = True, "gemini_transport_failure"
            except (UnicodeError, ValueError):
                raise ProviderError("gemini_invalid_response_envelope") from None
            if not transient or attempt == 2:
                raise ProviderError(code) from None
            self.sleep(2 ** attempt)

    def available(self):
        info = self.request("")
        if "generateContent" not in info.get("supportedGenerationMethods", []):
            raise ProviderError("gemini_generation_unavailable")

    def generate(self, packages):
        started = self.clock()
        response = self.request(":generateContent", {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps({"candidates": packages})}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 1024,
                                 "responseMimeType": "application/json", "responseJsonSchema": SCHEMA,
                                 "thinkingConfig": {"thinkingLevel": "minimal"}},
        })
        candidates = response.get("candidates") or [{}]
        parts = candidates[0].get("content", {}).get("parts", [])
        usage = response.get("usageMetadata", {})
        return Generation("".join(part.get("text", "") for part in parts if not part.get("thought")),
                          usage.get("promptTokenCount"), usage.get("candidatesTokenCount"),
                          round((self.clock() - started) * 1000), response.get("modelVersion"))


def retry_seconds(value, now):
    if not value:
        return 60
    try:
        return max(0, int(value))
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(0, int((date - datetime.fromtimestamp(now, timezone.utc)).total_seconds()))
        except (ValueError, TypeError, OverflowError):
            return 60
