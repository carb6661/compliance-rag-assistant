from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from compliance_rag import audit, facts, recovery
from compliance_rag.authorization import ReaderGrant, ReadIdentity
from compliance_rag.conditions import WriteCondition, WriteRejected
from compliance_rag.facts_demo import TEXT, CONFIG, SCOPE, card_input
from compliance_rag.knowledge import KnowledgeStore, SearchRequest
from compliance_rag.models import IngestConfig

NAME = "synthetic.md"
ITEM = {"subject":"restore-drill","property":"interval"}
READER = ReadIdentity("synthetic-reader","a"*64)


@pytest.fixture
def store(tmp_path):
    store = KnowledgeStore(tmp_path/"original.sqlite3")
    store.ingest(TEXT,NAME,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    facts.replace(store,NAME,[facts.CardInput(**card_input(store,NAME,**ITEM,quote="隔离恢复演练每21天执行一次。",value="21天"))],
        condition=WriteCondition.match(facts.read(store,NAME)["fact_set_etag"]))
    store.replace_access(NAME,[ReaderGrant(READER.principal_id,READER.credential_sha256)],
        condition=WriteCondition.match(store.source_access(NAME)["access_etag"]))
    return store


@pytest.fixture
def bundle(store,tmp_path):
    directory = tmp_path/"bundle"
    recovery.backup(store.path,directory)
    return directory


def sql_rows(path,table):
    with closing(sqlite3.connect(path)) as db:
        return db.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()


def rewrite_manifest(bundle):
    path = bundle/"manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["database_bytes"],data["database_sha256"] = recovery._digest(bundle/"knowledge.sqlite3")
    path.write_text(json.dumps(data),encoding="utf-8")


def test_backup_preserves_all_logical_state_and_does_not_initialize_or_migrate(store,bundle,monkeypatch):
    before = store.path.read_bytes()
    monkeypatch.setattr(KnowledgeStore,"__init__",lambda *a,**k:pytest.fail("must not open mutating store"))
    manifest = recovery.verify(bundle)
    assert manifest.snapshot.revision == 3 and manifest.snapshot.reader_grants == manifest.snapshot.fact_sets == 1
    for table in recovery.TABLES:
        assert sql_rows(store.path,table) == sql_rows(bundle/"knowledge.sqlite3",table)
    assert store.path.read_bytes() == before
    assert {p.name for p in bundle.iterdir()} == {"knowledge.sqlite3","manifest.json"}
    encoded = (bundle/"manifest.json").read_text(encoding="utf-8")
    assert TEXT not in encoded and NAME not in encoded and READER.credential_sha256 not in encoded


def test_restore_rotates_epoch_invalidates_all_old_maintenance_tokens_and_requires_both_reviews(store,bundle,tmp_path):
    old_source = store.source(NAME)
    old_access = store.source_access(NAME)
    old_facts = facts.read(store,NAME)
    old_history = store.audit_page()["events"]
    original = store.path.read_bytes(); backup_bytes = (bundle/"knowledge.sqlite3").read_bytes()
    out = tmp_path/"restored"
    receipt = recovery.restore(bundle,out)
    assert receipt["database_sha256_at_recovery"] == hashlib.sha256((out/"knowledge.sqlite3").read_bytes()).hexdigest()
    restored = KnowledgeStore(out/"knowledge.sqlite3")
    assert receipt["revision"] == 4 and receipt["reader_grants_cleared"] == receipt["fact_sets_cleared"] == 1
    assert restored.instance_id != store.instance_id
    assert restored.source(NAME)["normalized_text"] == old_source["normalized_text"]
    for table in ("sources","chunks"):
        assert sql_rows(store.path,table) == sql_rows(restored.path,table)
    assert restored.audit_page()["events"][:3] == old_history
    event = restored.audit_page()["events"][-1]
    assert event["action"] == "store_recovered" and event["actor_kind"] == "local" and event["actor_id"] is None
    assert event["before_state"]["backup_sha256"] == recovery.verify(bundle).database_sha256
    assert TEXT not in json.dumps(event) and READER.credential_sha256 not in json.dumps(event)
    with pytest.raises(WriteRejected):
        restored.delete(NAME,condition=WriteCondition.match(old_source["source_etag"]))
    with pytest.raises(WriteRejected):
        restored.replace_access(NAME,[],condition=WriteCondition.match(old_access["access_etag"]))
    with pytest.raises(WriteRejected):
        facts.replace(restored,NAME,[],condition=WriteCondition.match(old_facts["fact_set_etag"]))
    with pytest.raises(audit.AuditCursorError):
        restored.audit_page(audit.AuditPageRequest(cursor=audit.AuditCursor(instance_id=store.instance_id,after_seq=0,through_seq=3)))
    request = SearchRequest(question="隔离恢复演练",scope=SCOPE)
    assert restored.search(request,identity=READER)["hits"] == []
    assert restored.search(request)["hits"]  # Trusted local bypass remains explicitly trusted.
    assert facts.answer(restored,facts.AnswerRequest(scope=SCOPE,items=[ITEM]),identity=READER)["answers"] == []
    restored.replace_access(NAME,[ReaderGrant(READER.principal_id,READER.credential_sha256)],
        condition=WriteCondition.match(restored.source_access(NAME)["access_etag"]))
    assert restored.search(request,identity=READER)["hits"]
    assert facts.answer(restored,facts.AnswerRequest(scope=SCOPE,items=[ITEM]),identity=READER)["answers"] == []
    assert store.path.read_bytes() == original and (bundle/"knowledge.sqlite3").read_bytes() == backup_bytes
    assert not (out/"staging.sqlite3").exists()
    assert json.loads((out/"recovery.json").read_text())["database_sha256_at_recovery"] == receipt["database_sha256_at_recovery"]


def test_committed_wal_and_concurrent_writer_are_in_one_pinned_snapshot(store,tmp_path,monkeypatch):
    with closing(sqlite3.connect(store.path)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        writer.execute("BEGIN")
        writer.execute("SELECT value FROM settings WHERE key='revision'").fetchone()
        store.replace_access(NAME,[],condition=WriteCondition.match(store.source_access(NAME)["access_etag"]))
        assert Path(str(store.path)+"-wal").stat().st_size > 0
        check = recovery._check_copy_budget
        progressed = []
        def during_copy(*args):
            check(*args)
            if not progressed:
                progressed.append(True)
                store.replace_access(NAME,[ReaderGrant(READER.principal_id,READER.credential_sha256)],
                    condition=WriteCondition.match(store.source_access(NAME)["access_etag"]))
        monkeypatch.setattr(recovery,"_check_copy_budget",during_copy)
        result = recovery.backup(store.path,tmp_path/"wal-backup")
        assert progressed and result.snapshot.revision == 4 and result.snapshot.reader_grants == 0
        assert store.revision() == 5 and store.source_access(NAME)["readers"] == [READER.principal_id]
        assert recovery.verify(tmp_path/"wal-backup").snapshot == result.snapshot


def test_in_flight_write_is_excluded(store,tmp_path):
    with closing(sqlite3.connect(store.path)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE settings SET value='999' WHERE key='revision'")
        result = recovery.backup(store.path,tmp_path/"uncommitted")
        assert result.snapshot.revision == 3
        db.rollback()


def test_restore_preserves_actual_vector_bytes_without_loading_embedder(tmp_path):
    class SyntheticEmbedder:
        identity = "synthetic-protocol-test-vector-not-a-real-model"
        dimension = 2
        def documents(self,texts):
            return [[0.,1.] for _ in texts]
    source = KnowledgeStore(tmp_path/"vectors.sqlite3",embedder=SyntheticEmbedder())
    source.ingest(TEXT,NAME,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
    bundle = tmp_path/"vector-bundle"
    manifest = recovery.backup(source.path,bundle)
    recovery.restore(bundle,tmp_path/"vector-restored")
    target = tmp_path/"vector-restored/knowledge.sqlite3"
    assert sql_rows(source.path,"chunks") == sql_rows(target,"chunks")
    assert manifest.snapshot.dimension == 2
    assert dict(sql_rows(target,"settings"))["embedding"] == SyntheticEmbedder.identity
    with pytest.raises(ValueError):
        KnowledgeStore(target)  # Normal runtime still demands the correct embedder identity.


@pytest.mark.parametrize("operation",["backup","restore"])
@pytest.mark.parametrize("existing",["empty-directory","file"])
def test_destinations_never_overwrite_even_empty_paths(store,bundle,tmp_path,operation,existing):
    out = tmp_path/"occupied"
    if existing == "file":
        out.write_bytes(b"preserve user data")
    else:
        out.mkdir()
    with pytest.raises(FileExistsError):
        recovery.backup(store.path,out) if operation == "backup" else recovery.restore(bundle,out)
    assert out.read_bytes() == b"preserve user data" if existing == "file" else list(out.iterdir()) == []


@pytest.mark.parametrize("change",["manifest-missing","database-missing","manifest-truncated","manifest-big",
    "extra-file","wal-sidecar","database-truncated","digest-mismatch","snapshot-mismatch","bool-revision","extra-key","duplicate-key"])
def test_incomplete_corrupt_or_ambiguous_bundles_are_rejected(bundle,tmp_path,change):
    path = bundle/"manifest.json"
    data = json.loads(path.read_text())
    if change == "manifest-missing": path.unlink()
    elif change == "database-missing": (bundle/"knowledge.sqlite3").unlink()
    elif change == "manifest-truncated": path.write_text('{"format":')
    elif change == "manifest-big": path.write_text("x"*(recovery.MAX_MANIFEST+1))
    elif change == "extra-file": (bundle/"other.json").write_text("{}")
    elif change == "wal-sidecar": (bundle/"knowledge.sqlite3-wal").write_bytes(b"untrusted")
    elif change == "database-truncated": (bundle/"knowledge.sqlite3").write_bytes(b"SQLite format 3\x00")
    elif change == "digest-mismatch": data["database_sha256"] = "0"*64
    elif change == "snapshot-mismatch": data["snapshot"]["revision"] = 4
    elif change == "bool-revision": data["snapshot"]["revision"] = True
    elif change == "extra-key": data["database_path"] = "../escape.sqlite3"
    elif change == "duplicate-key": path.write_text(path.read_text().replace('"revision": 3','"revision": 9, "revision": 3'))
    if change in ("digest-mismatch","snapshot-mismatch","bool-revision","extra-key"):
        path.write_text(json.dumps(data))
    with pytest.raises((recovery.RecoveryError,ValueError,sqlite3.Error)):
        recovery.restore(bundle,tmp_path/"must-not-exist")
    assert not (tmp_path/"must-not-exist").exists()


@pytest.mark.parametrize("sql",[
    "UPDATE settings SET value='4' WHERE key='schema'",
    "UPDATE settings SET value='999999999999999' WHERE key='revision'",
    "DELETE FROM maintenance_events WHERE revision=2",
    "UPDATE settings SET value='4' WHERE key='audit_start_revision'",
    "UPDATE source_grants SET source='missing.md'",
    "CREATE TABLE unexpected (x TEXT)",
    "CREATE VIEW misleading AS SELECT * FROM sources",
    "CREATE TRIGGER unexpected AFTER DELETE ON source_grants BEGIN DELETE FROM chunks; END",
    "DROP TABLE source_fact_sets",
],ids=["schema","huge-revision","history-gap","floor","foreign-key","table","view","trigger","missing-table"])
def test_recomputed_digest_does_not_bypass_structural_and_history_checks(bundle,tmp_path,sql):
    with closing(sqlite3.connect(bundle/"knowledge.sqlite3")) as db:
        db.execute(sql); db.commit()
    rewrite_manifest(bundle)
    with pytest.raises((recovery.RecoveryError,ValueError,sqlite3.Error)):
        recovery.restore(bundle,tmp_path/"invalid")
    assert not (tmp_path/"invalid").exists()


@pytest.mark.parametrize("when",["before","after"])
def test_recovery_audit_failure_rolls_back_epoch_grants_facts_and_revision(store,bundle,tmp_path,monkeypatch,when):
    original_append = audit.append
    def fail(db,**kwargs):
        if when == "after": original_append(db,**kwargs)
        raise sqlite3.OperationalError("synthetic local SQL failure with private text")
    monkeypatch.setattr(audit,"append",fail)
    out = tmp_path/"failed"
    with pytest.raises(sqlite3.OperationalError):
        recovery.restore(bundle,out)
    assert not (out/"knowledge.sqlite3").exists() and not (out/"recovery.json").exists()
    for table in recovery.TABLES:
        assert sql_rows(out/"staging.sqlite3",table) == sql_rows(bundle/"knowledge.sqlite3",table)
    assert sql_rows(out/"staging.sqlite3","sqlite_sequence") == sql_rows(bundle/"knowledge.sqlite3","sqlite_sequence")


def test_full_audit_does_not_get_bypassed_by_recovery(bundle,tmp_path,monkeypatch):
    monkeypatch.setattr(audit,"MAX_EVENTS",3)
    out = tmp_path/"full"
    with pytest.raises(audit.AuditCapacityError):
        recovery.restore(bundle,out)
    assert not (out/"knowledge.sqlite3").exists()
    assert len(sql_rows(out/"staging.sqlite3","source_grants")) == 1


def test_failed_receipt_does_not_publish_and_retry_cannot_overwrite(bundle,tmp_path,monkeypatch):
    def fail(*args): raise OSError("synthetic disk full")
    monkeypatch.setattr(recovery,"_json_file",fail)
    out = tmp_path/"disk-full"
    with pytest.raises(OSError): recovery.restore(bundle,out)
    assert not (out/"knowledge.sqlite3").exists()
    assert sql_rows(out/"staging.sqlite3","source_grants") == []
    with pytest.raises(FileExistsError): recovery.restore(bundle,out)


def test_bundle_changed_between_verification_and_copy_is_detected(bundle,tmp_path,monkeypatch):
    original = recovery._new_directory
    def change(path):
        result = original(path)
        with (bundle/"knowledge.sqlite3").open("ab") as stream: stream.write(b"changed")
        return result
    monkeypatch.setattr(recovery,"_new_directory",change)
    out = tmp_path/"race"
    with pytest.raises(recovery.RecoveryError): recovery.restore(bundle,out)
    assert not (out/"knowledge.sqlite3").exists()


def test_concurrent_restore_has_one_exclusive_destination_owner(bundle,tmp_path):
    def run(_):
        try:
            recovery.restore(bundle,tmp_path/"single"); return "restored"
        except FileExistsError: return "occupied"
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(run,range(4)))
    assert results.count("restored") == 1 and results.count("occupied") == 3
    assert KnowledgeStore(tmp_path/"single/knowledge.sqlite3").revision() == 4


@pytest.mark.parametrize("failure",["time","bytes"])
def test_copy_budget_failure_never_creates_valid_bundle(store,tmp_path,monkeypatch,failure):
    if failure == "time": monkeypatch.setattr(recovery,"COPY_SECONDS",-1)
    else: monkeypatch.setattr(recovery,"MAX_BYTES",1024)
    out = tmp_path/"over-budget"
    with pytest.raises(recovery.RecoveryError): recovery.backup(store.path,out)
    assert not (out/"manifest.json").exists()


@pytest.mark.parametrize("page_size",[512,4096,65536])
def test_copy_budget_uses_actual_sqlite_page_size(page_size):
    recovery._check_copy_budget(0,0,recovery.MAX_BYTES//page_size, recovery.time.monotonic(),page_size)
    with pytest.raises(recovery.RecoveryError):
        recovery._check_copy_budget(0,0,recovery.MAX_BYTES//page_size+1,recovery.time.monotonic(),page_size)


def test_cli_real_subprocess_backup_verify_restore_and_static_failure(store,tmp_path):
    def run(*arguments):
        return subprocess.run([sys.executable,"-X","utf8","-m","compliance_rag.recovery",*map(str,arguments)],
            text=True,encoding="utf-8",capture_output=True,timeout=20)
    bundle = tmp_path/"cli-bundle"
    for arguments,expected in [(("backup","--db",store.path,"--out",bundle),"backup_created"),
        (("verify","--bundle",bundle),"backup_verified"),
        (("restore","--bundle",bundle,"--out",tmp_path/"cli-restored"),"recovered_requires_manual_cutover_and_review")]:
        result = run(*arguments)
        assert result.returncode == 0 and not result.stderr
        assert json.loads(result.stdout)["status"] == expected
        assert str(tmp_path) not in result.stdout and READER.credential_sha256 not in result.stdout
    result = run("backup","--db",store.path,"--out",bundle)
    assert result.returncode == 2 and str(tmp_path) not in result.stderr and not result.stdout
    missing = tmp_path/"private-nonexistent.sqlite3"
    result = run("backup","--db",missing,"--out",tmp_path/"not-created")
    assert result.returncode == 2 and missing.name not in result.stderr and not missing.exists()


def test_empty_database_and_two_restores_do_not_reuse_epochs(tmp_path):
    empty = KnowledgeStore(tmp_path/"empty.sqlite3")
    bundle = tmp_path/"empty-bundle"
    recovery.backup(empty.path,bundle)
    a = recovery.restore(bundle,tmp_path/"a"); b = recovery.restore(bundle,tmp_path/"b")
    assert a["revision"] == b["revision"] == 1
    assert len({a["instance_id"],b["instance_id"],empty.instance_id}) == 3


def test_backup_keeps_traces_but_activation_clears_them(store,tmp_path):
    store.record_trace({"trace_id":"synthetic-trace","revision":3,"status":"answered","reason":"synthetic",
        "retrieval":"bm25","generation":"extractive","candidates":1,"citations":1,"total_ms":1.0})
    bundle = tmp_path/"trace-bundle"
    manifest = recovery.backup(store.path,bundle)
    receipt = recovery.restore(bundle,tmp_path/"trace-restored")
    assert manifest.snapshot.traces == receipt["traces_cleared"] == 1
    assert store.trace("synthetic-trace") is not None
    assert KnowledgeStore(tmp_path/"trace-restored/knowledge.sqlite3").trace("synthetic-trace") is None


def test_unicode_space_and_hash_in_paths_are_sqlite_uri_encoded(store,tmp_path):
    directory = tmp_path/"合规 资料#库"
    directory.mkdir()
    source = directory/"源# 库.sqlite3"
    source.write_bytes(store.path.read_bytes())
    manifest = recovery.backup(source,directory/"备份")
    assert recovery.verify(directory/"备份") == manifest
    recovery.restore(directory/"备份",directory/"恢复")
    assert KnowledgeStore(directory/"恢复/knowledge.sqlite3").source(NAME)["normalized_text"] == TEXT


def test_demo_matches_committed_report():
    from compliance_rag.recovery_demo import demonstrate
    expected = Path(__file__).resolve().parents[1]/"examples/evaluation/private-recovery.json"
    assert demonstrate() == json.loads(expected.read_text(encoding="utf-8"))
