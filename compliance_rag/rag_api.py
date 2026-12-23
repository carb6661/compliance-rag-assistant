"""Private local application endpoints; endpoints cannot set paths, providers or secrets."""
import os
import sqlite3
import threading

from fastapi import APIRouter, Request
from pydantic import Field, field_validator
from starlette.responses import JSONResponse

from .generation import AskRequest, RagService, generator_from_env
from .knowledge import KnowledgeStore, SearchRequest
from .models import IngestConfig, MAX_BYTES, StrictModel
from .parser import InputError, source_label
from .conditions import WriteRejected, from_headers
from .access import work, read_identity, audit_actor
from .authorization import ReaderGrant
from .audit import AuditPageRequest, AuditCapacityError, AuditCursorError
from . import evidence, facts

router = APIRouter()
LOCK = threading.Lock()


class IngestRequest(StrictModel):
    text: str = Field(max_length=MAX_BYTES)
    source_name: str = Field(min_length=1, max_length=256)
    config: IngestConfig = Field(default_factory=IngestConfig)

    @field_validator("source_name")
    @classmethod
    def validate_label(cls, value):
        return source_label(value)


class DeleteRequest(StrictModel):
    source_name: str = Field(min_length=1, max_length=256)

    @field_validator("source_name")
    @classmethod
    def validate_label(cls, value):
        return source_label(value)


class AccessUpdateRequest(DeleteRequest):
    readers: list[str] = Field(max_length=16)

    @field_validator("readers")
    @classmethod
    def unique_readers(cls, value):
        import re
        if len(set(value)) != len(value) or any(not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", item) for item in value):
            raise ValueError("invalid or duplicate readers")
        return value


def service(request):
    with LOCK:
        if request.app.state.rag_service is None:
            embedder = None
            model_path = os.getenv("RAG_EMBEDDING_MODEL_PATH")
            if model_path:
                from .embeddings import ChineseEmbedder
                embedder = ChineseEmbedder(model_path)
            store = KnowledgeStore(os.getenv("RAG_DB_PATH", "output/knowledge.sqlite3"), embedder)
            request.app.state.rag_service = RagService(store, generator_from_env())
        return request.app.state.rag_service


@router.get("/v1/library")
def inventory(request: Request):
    with work(request):
        return JSONResponse(service(request).store.inventory(), headers={"Cache-Control":"no-store"})


@router.post("/v1/library/ingest")
def ingest(payload: IngestRequest, request: Request):
    with work(request):
        condition = from_headers(request.headers)
        result = service(request).store.ingest(payload.text, payload.source_name, payload.config,
                                               condition=condition, actor=audit_actor(request))
        return JSONResponse(result, headers={"ETag": result["source_etag"], "Cache-Control": "no-store"})


@router.post("/v1/library/source")
def source(payload: DeleteRequest, request: Request):
    with work(request):
        result = service(request).store.source(payload.source_name)
        if result is None:
            return JSONResponse({"error": "source not found"}, status_code=404, headers={"Cache-Control": "no-store"})
        return JSONResponse(result, headers={"ETag": result["source_etag"], "Cache-Control": "no-store"})


@router.post("/v1/library/remove")
def remove(payload: DeleteRequest, request: Request):
    with work(request):
        condition = from_headers(request.headers, delete=True)
        return JSONResponse(service(request).store.delete(payload.source_name, condition=condition, actor=audit_actor(request)),
                            headers={"Cache-Control":"no-store"})


@router.post("/v1/search")
def search(payload: SearchRequest, request: Request):
    with work(request):
        result = service(request).store.search(payload, identity=read_identity(request))
        if result.get("invalidated"):
            return JSONResponse({"error": "knowledge_or_access_changed", "hits": [], "candidate_count": 0}, status_code=409)
        return result


@router.post("/v1/evidence")
def replay_evidence(payload: evidence.EvidenceRequest, request: Request):
    with work(request):
        try:
            return evidence.replay(service(request).store, payload, identity=read_identity(request))
        except evidence.EvidenceUnavailable:
            return JSONResponse({"error": "evidence_unavailable"}, status_code=404)
        except evidence.EvidenceChanged:
            return JSONResponse({"error": "knowledge_or_access_changed"}, status_code=409)


@router.post("/v1/ask")
def ask(payload: AskRequest, request: Request):
    with work(request, external=payload.generation == "llm"):
        return service(request).ask(payload, identity=read_identity(request))


@router.post("/v1/library/access")
def source_access(payload: DeleteRequest, request: Request):
    with work(request):
        result = service(request).store.source_access(payload.source_name)
        if result is None:
            return JSONResponse({"error": "source not found"}, status_code=404)
        return JSONResponse(result, headers={"ETag": result["access_etag"]})


@router.post("/v1/library/access/update")
def replace_access(payload: AccessUpdateRequest, request: Request):
    with work(request):
        condition = from_headers(request.headers, delete=True)
        available = {p.id: p for p in request.app.state.access_policy.principals if p.role != "maintainer"}
        if any(reader not in available for reader in payload.readers):
            raise InputError("readers must be configured query principals")
        grants = [ReaderGrant(reader, available[reader].token_sha256) for reader in payload.readers]
        result = service(request).store.replace_access(payload.source_name, grants, condition=condition, actor=audit_actor(request))
        return JSONResponse(result, headers={"ETag": result["access_etag"]})


@router.post("/v1/audit/events")
def audit_events(payload: AuditPageRequest, request: Request):
    with work(request):
        return service(request).store.audit_page(payload)


@router.post("/v1/facts/source")
def source_facts(payload: facts.SourceRequest, request: Request):
    with work(request):
        result = facts.read(service(request).store, payload.source_name)
        if result is None:
            return JSONResponse({"error": "source not found"}, status_code=404)
        return JSONResponse(result, headers={"ETag": result["fact_set_etag"]})


@router.post("/v1/facts/review")
def review_facts(payload: facts.ReviewRequest, request: Request):
    with work(request):
        result = facts.replace(service(request).store, payload.source_name, payload.cards,
            condition=from_headers(request.headers, delete=True), actor=audit_actor(request))
        return JSONResponse(result, headers={"ETag": result["fact_set_etag"]})


@router.post("/v1/facts/answer")
def answer_facts(payload: facts.AnswerRequest, request: Request):
    with work(request):
        return facts.answer(service(request).store, payload, identity=read_identity(request))


@router.get("/v1/traces/{trace_id}")
def trace(trace_id: str, request: Request):
    with work(request):
        return read_trace(trace_id, request)


def read_trace(trace_id, request):
    if len(trace_id) != 32 or any(c not in "0123456789abcdef" for c in trace_id):
        return JSONResponse({"error": "trace not found"}, status_code=404)
    result = service(request).store.trace(trace_id)
    return result if result else JSONResponse({"error": "trace not found"}, status_code=404)


def attach(app):
    app.include_router(router)

    @app.exception_handler(AuditCursorError)
    def invalid_audit_cursor(request, error):
        return JSONResponse({"error": "audit_snapshot_mismatch; restart the export from the first page"},
                            status_code=409, headers={"Cache-Control": "no-store"})

    @app.exception_handler(AuditCapacityError)
    def audit_full(request, error):
        return JSONResponse({"error": "audit_capacity_exhausted; mutation rolled back; administrator action required"},
                            status_code=503, headers={"Cache-Control": "no-store"})

    @app.exception_handler(WriteRejected)
    def rejected_write(request, error):
        return JSONResponse({"error": error.code, "advice": "Read and review the current source before retrying; never overwrite automatically."},
                            status_code=error.status, headers={"Cache-Control": "no-store"})

    @app.exception_handler(InputError)
    def invalid(request, error):
        return JSONResponse({"error": "invalid source, scope or index configuration; no content echoed"}, status_code=422)

    @app.exception_handler(sqlite3.Error)
    def unavailable(request, error):
        return JSONResponse({"error": "knowledge store unavailable; no partial result"}, status_code=503)

    @app.exception_handler(ValueError)
    def bad_configuration(request, error):
        return JSONResponse({"error": "model or index configuration failed validation"}, status_code=503)
