"""Operator-only private SQLite backups and fail-closed recovery to a fresh directory.

Not an untrusted database importer, encrypted vault, automatic failover or archive purge.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from . import __version__, audit

MAX_BYTES = 256 * 1024 * 1024
MAX_MANIFEST = 16 * 1024
COPY_SECONDS = 30
TABLES = ("settings", "sources", "chunks", "source_grants", "source_fact_sets", "traces", "maintenance_events")


class RecoveryError(Exception):
    """Static public error; underlying paths, SQL and content are never printed by the CLI."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Snapshot(Strict):
    schema_version: Literal["5", "6"]
    instance_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    revision: int = Field(ge=0, lt=2**63-1)
    embedding: str = Field(min_length=1, max_length=1024)
    dimension: int = Field(ge=0, le=65536)
    audit_start_revision: int = Field(ge=0)
    audit_through_seq: int = Field(ge=0)
    sources: int = Field(ge=0, le=32)
    chunks: int = Field(ge=0, le=2000)
    reader_grants: int = Field(ge=0, le=512)
    fact_sets: int = Field(ge=0, le=32)
    traces: int = Field(ge=0, le=1000)
    events: int = Field(ge=0, le=10_000)


class Manifest(Strict):
    format: Literal["rag-private-backup-v1"]
    application_version: str = Field(min_length=1, max_length=32)
    created_at_utc: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
    database_bytes: int = Field(ge=1, le=MAX_BYTES)
    database_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    snapshot: Snapshot


def _connection(path, *, immutable=False):
    uri = Path(path).resolve().as_uri() + "?mode=ro" + ("&immutable=1" if immutable else "")
    db = sqlite3.connect(uri, uri=True, timeout=1)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def _file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise RecoveryError("invalid recovery file")
    return path


def _digest(path):
    hasher = hashlib.sha256()
    count = 0
    with _file(path).open("rb") as stream:
        while block := stream.read(64 * 1024):
            count += len(block)
            if count > MAX_BYTES:
                raise RecoveryError("recovery byte budget exceeded")
            hasher.update(block)
    return count, hasher.hexdigest()


def _inspect(path):
    # Only closed, standalone candidates: immutable avoids ever creating sidecars.
    with closing(_connection(path, immutable=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise RecoveryError("invalid database integrity")
        objects = db.execute("SELECT type,name FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'").fetchall()
        if ({name for kind, name in objects if kind == "table"} != set(TABLES)
                or any(kind not in ("table", "index") for kind, _ in objects)):
            raise RecoveryError("unexpected database objects")
        settings = dict(db.execute("SELECT key,value FROM settings"))
        counts = {table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES[1:]}
        snapshot = Snapshot(schema_version=settings["schema"], instance_id=settings["instance_id"],
            revision=int(settings["revision"]), embedding=settings["embedding"], dimension=int(settings["dimension"]),
            audit_start_revision=int(settings["audit_start_revision"]),
            audit_through_seq=db.execute("SELECT coalesce(max(seq),0) FROM maintenance_events").fetchone()[0],
            sources=counts["sources"], chunks=counts["chunks"], reader_grants=counts["source_grants"],
            fact_sets=counts["source_fact_sets"], traces=counts["traces"], events=counts["maintenance_events"])
        revisions = [r[0] for r in db.execute("SELECT revision FROM maintenance_events ORDER BY seq")]
        if (not 0 <= snapshot.revision-snapshot.audit_start_revision <= audit.MAX_EVENTS
                or revisions != list(range(snapshot.audit_start_revision+1, snapshot.revision+1))):
            raise RecoveryError("incomplete committed audit history")
        # Explicitly check columns needed by activation, without opening a mutating KnowledgeStore.
        db.execute("SELECT name,source_hash,config_hash,normalized_text,generation,access_generation FROM sources LIMIT 0")
        db.execute("SELECT chunk_id,source,standard_code,edition,level,security_class,title,content,metadata,vector FROM chunks LIMIT 0")
        db.execute("SELECT source,principal_id,credential_sha256 FROM source_grants LIMIT 0")
        db.execute("SELECT source,generation,cards,actor_kind,actor_id FROM source_fact_sets LIMIT 0")
        db.execute("SELECT seq,revision,at_utc,actor_kind,actor_id,action,source,before_state,after_state FROM maintenance_events LIMIT 0")
        db.execute("SELECT trace_id,revision,status,reason,retrieval,generation,candidates,citations,total_ms FROM traces LIMIT 0")
        return snapshot


def _check_copy_budget(status, remaining, total, started, page_size):
    if total * page_size > MAX_BYTES or time.monotonic()-started > COPY_SECONDS:
        raise RecoveryError("backup copy budget exceeded")


def _copy_database(source, target):
    started = time.monotonic()
    with closing(_connection(source)) as reader, closing(sqlite3.connect(target)) as writer:
        # Pin a committed read snapshot; includes committed WAL frames, excludes in-flight writes.
        reader.execute("BEGIN")
        reader.execute("SELECT value FROM settings WHERE key='schema'").fetchone()
        page_size = reader.execute("PRAGMA page_size").fetchone()[0]
        if page_size * reader.execute("PRAGMA page_count").fetchone()[0] > MAX_BYTES:
            raise RecoveryError("backup byte budget exceeded")
        reader.backup(writer, pages=128, sleep=0.05,
            progress=lambda status, remaining, total: _check_copy_budget(status, remaining, total, started, page_size))
        writer.execute("PRAGMA journal_mode=DELETE")


def _json_file(path, value):
    # A complete JSON + matching digest is required; an interrupted file is never a valid bundle.
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        import os
        os.fsync(stream.fileno())


def _new_directory(path):
    path = Path(path)
    path.mkdir(mode=0o700)  # No parents, no overwrite, even an empty existing directory is rejected.
    return path


def backup(source, destination):
    """Take a private consistent snapshot; never migrate or mutate the live source."""
    source = _file(source)
    directory = _new_directory(destination)
    database = directory/"knowledge.sqlite3"
    _copy_database(source, database)
    snapshot = _inspect(database)
    size, digest = _digest(database)
    manifest = Manifest(format="rag-private-backup-v1", application_version=__version__,
        created_at_utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        database_bytes=size, database_sha256=digest, snapshot=snapshot)
    _json_file(directory/"manifest.json", manifest.model_dump())
    return manifest


def verify(directory):
    """Detect missing files, accidental corruption, unsupported schema and snapshot mismatch.

    SHA-256 is not authentication: the bundle and its directory must be operator-trusted.
    """
    directory = Path(directory)
    if directory.is_symlink() or not directory.is_dir() or {p.name for p in directory.iterdir()} != {"manifest.json", "knowledge.sqlite3"}:
        raise RecoveryError("invalid backup layout")
    path = _file(directory/"manifest.json")
    if path.stat().st_size > MAX_MANIFEST:
        raise RecoveryError("backup manifest budget exceeded")
    with path.open("rb") as stream:
        encoded = stream.read(MAX_MANIFEST+1)
    if len(encoded) > MAX_MANIFEST:
        raise RecoveryError("backup manifest budget exceeded")
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RecoveryError("ambiguous backup manifest")
            result[key] = value
        return result
    manifest = Manifest.model_validate(json.loads(encoded, object_pairs_hook=unique_object))
    database = _file(directory/"knowledge.sqlite3")
    if _digest(database) != (manifest.database_bytes, manifest.database_sha256) or _inspect(database) != manifest.snapshot:
        raise RecoveryError("backup snapshot mismatch")
    return manifest


def _activate(database, manifest):
    """One local maintenance transaction: new epoch, no revived ACL or fact approval."""
    snapshot = manifest.snapshot
    identity = uuid.uuid4().hex
    with closing(sqlite3.connect(database)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE settings SET value=? WHERE key='instance_id'", (identity,))
            db.execute("UPDATE settings SET value=? WHERE key='revision'", (str(snapshot.revision+1),))
            db.execute("DELETE FROM source_grants")
            db.execute("DELETE FROM source_fact_sets")
            db.execute("DELETE FROM traces")
            audit.append(db, actor=audit.AuditActor(), action="store_recovered", source="@store",
                revision=snapshot.revision+1,
                before={"backup_sha256":manifest.database_sha256,"instance_id":snapshot.instance_id,
                    "revision":snapshot.revision,"reader_grants":snapshot.reader_grants,"fact_sets":snapshot.fact_sets,"traces":snapshot.traces},
                after={"instance_id":identity,"revision":snapshot.revision+1,"reader_grants":0,"fact_sets":0,"traces":0})
    return {"format":"rag-private-recovery-v1", "backup_sha256":manifest.database_sha256,
        "instance_id":identity,"revision":snapshot.revision+1,
        "reader_grants_cleared":snapshot.reader_grants,"fact_sets_cleared":snapshot.fact_sets,"traces_cleared":snapshot.traces}


def restore(bundle, destination):
    """Recover only into a new local directory; operator must fence old services before cutover."""
    manifest = verify(bundle)
    directory = _new_directory(destination)
    staging = directory/"staging.sqlite3"
    # Never publish a canonical DB with the old epoch or backed-up approvals.
    with _file(Path(bundle)/"knowledge.sqlite3").open("rb") as source, staging.open("xb") as target:
        count = 0
        while block := source.read(64 * 1024):
            count += len(block)
            if count > MAX_BYTES:
                raise RecoveryError("recovery byte budget exceeded")
            target.write(block)
    # Recheck the bytes we actually copied, not just the earlier source path.
    if _digest(staging) != (manifest.database_bytes, manifest.database_sha256) or _inspect(staging) != manifest.snapshot:
        raise RecoveryError("recovery copy mismatch")
    receipt = _activate(staging, manifest)
    _inspect(staging)
    receipt["database_sha256_at_recovery"] = _digest(staging)[1]
    _json_file(directory/"recovery.json", receipt)
    staging.rename(directory/"knowledge.sqlite3")  # Last publication step; owned, fresh parent only.
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description="Private local RAG recovery; never upload backups.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("backup")
    create.add_argument("--db", required=True)
    create.add_argument("--out", required=True)
    check = commands.add_parser("verify")
    check.add_argument("--bundle", required=True)
    recover = commands.add_parser("restore")
    recover.add_argument("--bundle", required=True)
    recover.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "backup":
            result = backup(args.db, args.out)
            summary = {"status":"backup_created","revision":result.snapshot.revision,"events":result.snapshot.events}
        elif args.command == "verify":
            result = verify(args.bundle)
            summary = {"status":"backup_verified","revision":result.snapshot.revision,"events":result.snapshot.events}
        else:
            result = restore(args.bundle, args.out)
            summary = {key:result[key] for key in ("revision","reader_grants_cleared","fact_sets_cleared","traces_cleared")}
            summary["status"] = "recovered_requires_manual_cutover_and_review"
        print(json.dumps(summary))
        return 0
    except (RecoveryError, OSError, ValueError, KeyError, sqlite3.Error, audit.AuditCapacityError):
        print("Recovery operation failed; keep the original and inspect the private candidate offline.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
