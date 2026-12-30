import hashlib
import json
import logging
import os
import sys

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue, Worker
from sqlalchemy import update

from app.api.analysis import snapshot
from app.api.archive import load_archive
from app.api.config import MAX_UPLOAD, QUEUE, REDIS_URL, STORAGE
from app.api.db import Candidate, Case, Evidence, Investigation, LLMCall, Report, Session
from app.api.reports import reports
from research.evidence import SYSTEM_PROMPT, compact_json
from research.experiments import check_smoke
from research.gemini import Gemini, MODEL, ProviderError, SCHEMA
from research.ranking import validate_response

redis = Redis.from_url(REDIS_URL, socket_connect_timeout=2)
logger = logging.getLogger("tracepilot.worker")
USER_FAILURES = {"no_rankable_metrics"}


def provider():
    value = os.environ.get("LLM_PROVIDER", "none")
    if value not in {"none", "gemini"}:
        logger.warning("LLM_PROVIDER=%r is not 'none' or 'gemini' (lowercase); using rule-based fusion", value[:40])
        return "none"
    return value


def choose(case, evidence):
    order = evidence["ordering"]
    if case.source == "benchmark":
        return order, "Rule-based fusion (B1)", None, {}, None
    if provider() != "gemini":
        return order, "Rule-based fusion (B1)", None, {}, None
    baseline, packages = evidence["candidates"], evidence["packages"]
    ids = {pack["service"]: {entry["id"] for entry in pack["evidence"]} for pack in packages}
    call = {"model": MODEL, "status": "unavailable", "cached": False}
    try:
        client = Gemini(STORAGE / "gemini_quota.sqlite3")
        check_smoke(client, STORAGE)
        signature = compact_json([MODEL, SYSTEM_PROMPT, SCHEMA, packages])
        cache_key = "tracepilot:response:" + hashlib.sha256(signature).hexdigest()
        try:
            cached = redis.get(cache_key)
        except RedisError:
            cached = None
        if cached is None:
            response = client.generate(packages)
            text = response.text
            call.update(input_tokens=response.input_tokens, output_tokens=response.output_tokens,
                        latency_ms=response.latency_ms)
        else:
            text = cached.decode("utf-8")
            call["cached"] = True
        seen = validate_response(text, baseline, ids)
    except ProviderError as exc:
        call["status"] = exc.code
        return baseline, "BARO baseline (B0)", exc.code, {}, call
    call["status"] = seen.fallback or "ok"
    if seen.fallback:
        return baseline, "BARO baseline (B0)", seen.fallback, {}, call
    if not call["cached"]:
        try:
            redis.set(cache_key, text, ex=86400)
        except RedisError:
            pass
    return list(seen.order), "Gemini evidence re-ranking (M3)", None, {
        entry["service"]: entry for entry in seen.entries
    }, call


def mark_failed(job, connection, exc_type, value, traceback):
    mark_error(job.args[0])


def mark_error(investigation_id, code="investigation_failed"):
    with Session.begin() as db:
        db.execute(update(Investigation).where(
            Investigation.id == investigation_id, Investigation.state.in_(["queued", "running"])
        ).values(state="failed", fallback=code))


def run_investigation(investigation_id):
    with Session.begin() as db:
        changed = db.execute(update(Investigation).where(
            Investigation.id == investigation_id, Investigation.state == "queued"
        ).values(state="running"))
        if changed.rowcount != 1:
            return
        job = db.get(Investigation, investigation_id)
        case = db.get(Case, job.case_id)
    try:
        if case.source == "benchmark":
            evidence = case.payload
        else:
            with (STORAGE / f"{case.id}.zip").open("rb") as stream:
                injection, metrics, signals = load_archive(stream, MAX_UPLOAD)
            evidence = snapshot(metrics, injection, case.system, signals)
        order, mode, fallback, entries, call = choose(case, evidence)
        baseline = evidence["candidates"]
        observations = [entry for pack in evidence["packages"] for entry in pack["evidence"]]
        ranks = [{
            "rank": rank, "service": service, "baseline_rank": baseline.index(service) + 1,
            "reason": entries.get(service, {}).get("reason"),
            "confidence": entries.get(service, {}).get("confidence"),
            "evidence_refs": entries.get(service, {}).get("evidence_refs", [
                entry["id"] for pack in evidence["packages"] if pack["service"] == service
                for entry in pack["evidence"]
            ]),
        } for rank, service in enumerate(order, 1)]
        markdown, html = reports(case.name, mode, fallback, ranks, observations)
        with Session.begin() as db:
            job = db.get(Investigation, investigation_id)
            if job.state != "running":
                return
            job.state, job.mode, job.fallback = "completed", mode, fallback
            job.timeline, job.topology = evidence["timeline"], evidence["topology"]
            db.add_all([Candidate(investigation_id=investigation_id, **rank) for rank in ranks])
            db.add_all([Evidence(investigation_id=investigation_id, id=entry["id"],
                                 service=pack["service"], observation=entry)
                        for pack in evidence["packages"] for entry in pack["evidence"]])
            db.add(Report(investigation_id=investigation_id, markdown=markdown, html=html))
            if call:
                db.add(LLMCall(investigation_id=investigation_id, **call))
    except Exception as exc:
        logger.error(json.dumps({"event": "investigation_failed", "investigation_id": investigation_id,
                                 "error_type": type(exc).__name__}))
        mark_error(investigation_id, str(exc) if str(exc) in USER_FAILURES else "investigation_failed")


def main():
    if "--health" in sys.argv:
        return 0 if any(worker.name == "tracepilot-worker" for worker in Worker.all(connection=redis)) else 1
    Worker([Queue(QUEUE, connection=redis)], connection=redis, name="tracepilot-worker").work(
        logging_level="WARNING", with_scheduler=False
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
