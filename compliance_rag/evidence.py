"""Replay a current, source-authorized citation and bounded original context."""
import json

from pydantic import ConfigDict, Field, field_validator, model_validator

from .authorization import ReadIdentity
from .knowledge import Scope
from .models import StrictModel
from .parser import source_label


class EvidenceRequest(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_name: str = Field(min_length=1, max_length=256)
    chunk_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_etag: str = Field(pattern=r'^"[a-f0-9]{64}"$')
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    scope: Scope
    start_char: int = Field(ge=0, le=1048576, strict=True)
    end_char: int = Field(ge=1, le=1048576, strict=True)
    context_chars: int = Field(default=150, ge=0, le=500, strict=True)

    @field_validator("source_name")
    @classmethod
    def label(cls, value):
        return source_label(value)

    @model_validator(mode="after")
    def span(self):
        if not 4 <= self.end_char - self.start_char <= 2000:
            raise ValueError("evidence selection must contain 4..2000 characters")
        return self


class EvidenceUnavailable(Exception):
    pass


class EvidenceChanged(Exception):
    pass


def interval(text, start, end):
    return {"text": text[start:end], "start_char": start, "end_char": end,
            "start_line": text[:start].count("\n") + 1,
            "end_line": text[:end-1].count("\n") + 1}


def replay(store, request, *, identity=None):
    if not isinstance(request, EvidenceRequest) or identity is not None and not isinstance(identity, ReadIdentity):
        raise ValueError("typed request and server identity required")
    scope = request.scope
    with store.connect() as db:
        db.execute("BEGIN")
        revision = store._revision(db)
        sql = ("SELECT c.metadata,s.name,s.generation,s.source_hash,s.config_hash,s.normalized_text "
               "FROM chunks c JOIN sources s ON s.name=c.source WHERE c.chunk_id=? AND s.name=? "
               "AND c.standard_code=? AND c.edition=? AND c.level=?")
        params = [request.chunk_id, request.source_name, scope.standard_code, scope.edition, scope.security_level]
        if scope.security_class is not None:
            sql += " AND c.security_class=?"
            params.append(scope.security_class)
        if identity is not None and not identity.maintainer:
            sql += (" AND EXISTS (SELECT 1 FROM source_grants g WHERE g.source=s.name "
                    "AND g.principal_id=? AND g.credential_sha256=?)")
            params.extend([identity.principal_id, identity.credential_sha256])
        row = db.execute(sql, params).fetchone()
        if (row is None or store._source_etag(row) != request.source_etag
                or row["source_hash"] != request.source_sha256):
            raise EvidenceUnavailable()
        metadata = json.loads(row["metadata"])
        text = row["normalized_text"]
        lower, upper = metadata["起始字符"], metadata["结束字符"]
        if not 0 <= lower <= request.start_char < request.end_char <= upper <= len(text):
            raise EvidenceUnavailable()
        start = max(lower, request.start_char - request.context_chars)
        end = min(upper, request.end_char + request.context_chars)
        result = {
            "revision": revision,
            "source": request.source_name,
            "source_etag": request.source_etag,
            "source_sha256": row["source_hash"],
            "chunk_id": request.chunk_id,
            "metadata": metadata,
            "selection": interval(text, request.start_char, request.end_char),
            "context": interval(text, start, end),
            "selection_in_context": {"start_char": request.start_char-start, "end_char": request.end_char-start},
        }
    check = {"revision": revision, "hits": [{"metadata": {"来源文件": request.source_name}}]}
    if not store.publication_valid(check, identity):
        raise EvidenceChanged()
    return result
