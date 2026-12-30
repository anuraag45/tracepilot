"""HTTP endpoints for local TracePilot investigation and benchmark replay."""

from datetime import datetime, timezone
import ipaddress
import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from redis import Redis
from redis.exceptions import RedisError
from rq import Queue
from sqlalchemy import select, text
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.archive import InvalidArchive, load_archive
from app.api.config import MAX_UPLOAD, ORIGIN, QUEUE, REDIS_URL, STORAGE, TRUSTED_PROXY_CIDRS
from app.api.db import Candidate, Case, Evidence, Investigation, Report, Session

logger = logging.getLogger("uvicorn.error")
redis = Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=3)
app = FastAPI(title="TracePilot", version="1.0.0", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[ORIGIN], allow_methods=["GET", "POST"],
                   allow_headers=["content-type", "x-case-name"])
RATE_SCRIPT = (
    "local count=redis.call('INCR',KEYS[1]); "
    "if count==1 then redis.call('EXPIRE',KEYS[1],65) end; return count"
)


def error(request, code, status):
    return JSONResponse({"error": {"code": code, "request_id": request.state.request_id}},
                        status_code=status)


ROUTING_ERRORS = {"Not Found": "not_found", "Method Not Allowed": "method_not_allowed"}


@app.exception_handler(StarletteHTTPException)
def http_error(request, exc):
    # Starlette raises its own HTTPException for unknown paths and wrong methods,
    # so handle the base class to keep one error shape for every response.
    detail = exc.detail if isinstance(exc.detail, str) else "request_rejected"
    response = error(request, ROUTING_ERRORS.get(detail, detail), exc.status_code)
    response.headers.update(exc.headers or {})
    return response


@app.exception_handler(RequestValidationError)
def invalid_request(request, exc):
    return error(request, "invalid_request", 422)


def parse_ip(value):
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    # A dual-stack socket reports IPv4 clients as ::ffff:a.b.c.d. Treat them as IPv4.
    return getattr(address, "ipv4_mapped", None) or address


def trusted(address):
    return any(address.version == network.version and address in network for network in TRUSTED_PROXY_CIDRS)


def bucket(address):
    if address.version == 6:
        return f"{ipaddress.ip_network(f'{address}/64', strict=False).network_address}/64"
    return str(address)


def client_ip(request):
    """Rate-limit identity. X-Forwarded-For is honoured only when the socket peer is a trusted proxy."""
    peer = request.client.host if request.client else "unknown"
    peer_ip = parse_ip(peer)
    if peer_ip is None:
        return peer
    if not trusted(peer_ip):
        return bucket(peer_ip)
    forwarded = request.headers.get("x-forwarded-for", "")
    if len(forwarded) <= 1024:
        for entry in reversed(forwarded.split(",")):
            address = parse_ip(entry)
            if address is None:
                break
            if not trusted(address):
                return bucket(address)
    return bucket(peer_ip)


@app.middleware("http")
async def protections(request: Request, call_next):
    request.state.request_id = str(uuid4())
    start = time.monotonic()
    try:
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin != ORIGIN:
                response = error(request, "origin_not_allowed", 403)
            else:
                source = client_ip(request)
                minute = int(time.time() // 60)
                key = f"tracepilot:write:{source}:{minute}"
                count = await run_in_threadpool(redis.eval, RATE_SCRIPT, 1, key)
                if count > 20:
                    response = error(request, "rate_limited", 429)
                    response.headers["Retry-After"] = "60"
                else:
                    response = await call_next(request)
        else:
            response = await call_next(request)
    except RedisError:
        response = error(request, "queue_unavailable", 503)
    except Exception as exc:
        logger.error(json.dumps({"event": "request_failure", "type": type(exc).__name__,
                                 "request_id": request.state.request_id}))
        response = error(request, "internal_error", 500)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    response.headers["Cache-Control"] = "no-store"
    logger.info(json.dumps({"event": "http_request", "request_id": request.state.request_id,
                            "method": request.method, "route": request.scope.get("path", ""),
                            "status": response.status_code, "ms": round((time.monotonic() - start) * 1000)}))
    return response


def case_payload(row):
    return {"id": row.id, "name": row.name, "system": row.system, "source": row.source,
            "fault": row.fault, "modality": row.modality, "injection": row.injection}


@app.get("/health")
def health():
    with Session() as db:
        db.execute(text("SELECT 1"))
    redis.ping()
    return {"status": "ok"}


@app.get("/cases")
def cases(limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0)):
    with Session() as db:
        return [case_payload(row) for row in db.scalars(select(Case).order_by(Case.name, Case.id)
                                                       .offset(offset).limit(limit))]


def inspect_and_store(path, name):
    try:
        with path.open("rb") as stream:
            injection, _, signals = load_archive(stream, MAX_UPLOAD)
    except InvalidArchive as exc:
        raise HTTPException(422, str(exc)) from None
    identifier = str(uuid4())
    final = STORAGE / f"{identifier}.zip"
    row = Case(id=identifier, name=name, system="Uploaded case", source="upload",
               injection=injection, modality=["metrics", *signals])
    path.replace(final)
    try:
        with Session.begin() as db:
            db.add(row)
    except Exception:
        final.unlink(missing_ok=True)
        raise
    return case_payload(row)


@app.post("/cases", status_code=201)
async def upload(request: Request):
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip()
    if content_type not in {"application/zip", "application/x-zip-compressed"}:
        raise HTTPException(415, "expected_zip_body")
    length = request.headers.get("content-length")
    if length and (not length.isdigit() or int(length) > MAX_UPLOAD):
        raise HTTPException(413, "upload_too_large")
    name = request.headers.get("x-case-name", "Uploaded case")
    if not 1 <= len(name) <= 100 or not all(c.isprintable() for c in name):
        raise HTTPException(422, "invalid_case_name")
    STORAGE.mkdir(parents=True, exist_ok=True)
    total = 0
    temp = None
    try:
        with NamedTemporaryFile(dir=STORAGE, delete=False) as target:
            temp = Path(target.name)
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_UPLOAD:
                    raise HTTPException(413, "upload_too_large")
                target.write(chunk)
        return await run_in_threadpool(inspect_and_store, temp, name)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


@app.post("/cases/{id}/investigate", status_code=202)
def investigate(id: UUID):
    from app.worker.main import mark_failed, run_investigation

    job_id = str(uuid4())
    with Session.begin() as db:
        if db.get(Case, str(id)) is None:
            raise HTTPException(404, "case_not_found")
        db.add(Investigation(id=job_id, case_id=str(id), state="queued"))
    try:
        Queue(QUEUE, connection=redis).enqueue(run_investigation, job_id, job_id=job_id,
                                              job_timeout=180, ttl=600, on_failure=mark_failed)
    except Exception:
        with Session.begin() as db:
            job = db.get(Investigation, job_id)
            if job.state == "queued":
                job.state, job.fallback = "failed", "queue_unavailable"
        raise HTTPException(503, "queue_unavailable") from None
    return {"id": job_id, "state": "queued"}


@app.get("/investigations/{id}")
def investigation(id: UUID):
    with Session() as db:
        job = db.get(Investigation, str(id))
        if job is None:
            raise HTTPException(404, "investigation_not_found")
        created = job.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if (job.state in {"queued", "running"}
                and (datetime.now(timezone.utc) - created).total_seconds() > 800):
            job.state, job.fallback = "failed", "investigation_expired"
            db.commit()
        report = db.get(Report, job.id)
        ranks = db.scalars(select(Candidate).where(Candidate.investigation_id == job.id)
                           .order_by(Candidate.rank)).all()
        signals = db.scalars(select(Evidence).where(Evidence.investigation_id == job.id)
                             .order_by(Evidence.service, Evidence.id)).all()
        return {"id": job.id, "state": job.state, "case": case_payload(db.get(Case, job.case_id)),
                "mode": job.mode, "fallback": job.fallback, "timeline": job.timeline,
                "topology": job.topology, "report_ready": report is not None,
                "ranking": [{"rank": item.rank, "service": item.service, "baseline_rank": item.baseline_rank,
                             "confidence": item.confidence, "reason": item.reason,
                             "evidence_refs": item.evidence_refs} for item in ranks],
                "evidence": [{"service": item.service, **item.observation} for item in signals]}


@app.get("/investigations/{id}/report")
def report(id: UUID, format: str = Query("markdown", pattern="^(markdown|html)$")):
    with Session() as db:
        item = db.get(Report, str(id))
        if item is None:
            raise HTTPException(404, "report_not_ready")
        if format == "html":
            return HTMLResponse(item.html)
        name = quote(f"tracepilot-{id}.md")
        return PlainTextResponse(item.markdown, media_type="text/markdown",
                                 headers={"Content-Disposition": f"attachment; filename={name}"})


@app.get("/benchmark/results")
def benchmark():
    root = Path("results")
    result = {}
    for stem in ("g0_reproduction", "dev_baselines", "dev_deterministic", "dev_ablations", "test_ablations"):
        path = root / f"{stem}.json"
        if path.is_file():
            value = json.loads(path.read_text(encoding="utf-8"))
            if stem.endswith("ablations") and not value.get("complete"):
                continue
            result[stem] = value
    return result
