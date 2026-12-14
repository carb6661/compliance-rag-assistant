"""Synthetic backup/rollback recovery using real SQLite and ASGI authorization routes."""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from fastapi.testclient import TestClient

from . import facts, recovery
from .access import AccessPolicy, AccessSettings
from .api import create_app
from .authorization import ReadIdentity, ReaderGrant
from .conditions import WriteCondition
from .facts_demo import TEXT, CONFIG, SCOPE, card_input
from .generation import RagService
from .knowledge import KnowledgeStore, SearchRequest
from .models import IngestConfig


def demonstrate():
    tokens = {r:secrets.token_urlsafe(32) for r in ("reader","maintainer")}
    digests = {r:hashlib.sha256(v.encode()).hexdigest() for r,v in tokens.items()}
    policy = AccessPolicy(AccessSettings(principals=[{"id":"synthetic-"+r,"role":r,"token_sha256":digests[r]} for r in tokens]))
    reader = ReadIdentity("synthetic-reader",digests["reader"])
    item = {"subject":"restore-drill","property":"interval"}
    with tempfile.TemporaryDirectory(prefix="rag-private-recovery-") as temporary:
        root = Path(temporary)
        store = KnowledgeStore(root/"original.sqlite3")
        name = "synthetic.md"
        store.ingest(TEXT,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
        facts.replace(store,name,[facts.CardInput(**card_input(store,name,**item,quote="隔离恢复演练每21天执行一次。",value="21天"))],
            condition=WriteCondition.match(facts.read(store,name)["fact_set_etag"]))
        store.replace_access(name,[ReaderGrant(reader.principal_id,reader.credential_sha256)],
            condition=WriteCondition.match(store.source_access(name)["access_etag"]))
        old_source = store.source(name)
        old_access = store.source_access(name)["access_etag"]
        old_facts = facts.read(store,name)["fact_set_etag"]
        old_cursor = store.audit_page()["snapshot"]
        assert facts.answer(store,facts.AnswerRequest(scope=SCOPE,items=[item]),identity=reader)["status"] == "supported"
        bundle = root/"backup"
        recovery.backup(store.path,bundle)
        # The live instance advances after the backup; recovering must not revive its old grants/drafts.
        store.replace_access(name,[],condition=WriteCondition.match(old_access))
        receipt = recovery.restore(bundle,root/"recovered")
        restored = KnowledgeStore(root/"recovered/knowledge.sqlite3")
        app = create_app(policy); app.state.rag_service = RagService(restored)
        headers = {r:{"Authorization":"Bearer "+v} for r,v in tokens.items()}
        with TestClient(app) as client:
            def ask():
                response = client.post("/v1/facts/answer",json={"scope":SCOPE,"items":[item]},headers=headers["reader"])
                assert response.status_code == 200
                return response.json()
            denied = ask(); assert denied["reason"] == "fact_not_available"
            stale_source = client.post("/v1/library/remove",json={"source_name":name},headers={**headers["maintainer"],"If-Match":old_source["source_etag"]})
            stale_acl = client.post("/v1/library/access/update",json={"source_name":name,"readers":["synthetic-reader"]},headers={**headers["maintainer"],"If-Match":old_access})
            stale_facts = client.post("/v1/facts/review",json={"source_name":name,"cards":[]},headers={**headers["maintainer"],"If-Match":old_facts})
            cursor = {"instance_id":old_cursor["instance_id"],"after_seq":0,"through_seq":old_cursor["through_seq"]}
            stale_audit = client.post("/v1/audit/events",json={"cursor":cursor},headers=headers["maintainer"])
            assert [r.status_code for r in (stale_source,stale_acl,stale_facts,stale_audit)] == [412,412,412,409]
            tag = restored.source_access(name)["access_etag"]
            assert client.post("/v1/library/access/update",json={"source_name":name,"readers":["synthetic-reader"]},headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            assert ask()["reason"] == "fact_not_available"  # Grant alone cannot revive removed fact approval.
            tag = facts.read(restored,name)["fact_set_etag"]
            card = card_input(restored,name,**item,quote="隔离恢复演练每21天执行一次。",value="21天")
            assert client.post("/v1/facts/review",json={"source_name":name,"cards":[card]},headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            supported = ask(); assert supported["answers"][0]["value"] == "21天"
        assert restored.source(name)["normalized_text"] == old_source["normalized_text"]
        history = restored.audit_page()["events"]
        assert history[3]["action"] == "store_recovered" and history[3]["actor_kind"] == "local"
        assert len(history) == 6 and recovery.verify(bundle).snapshot.revision == 3
        return {"format":"private-recovery-demo-v1","transport":"in-process-asgi+real-sqlite","real_llm":False,
            "data":"ai-assisted-original-synthetic-policy-and-review-plan",
            "backup_revision":3,"live_revision_after_backup":4,"recovered_revision_before_review":receipt["revision"],
            "old_grants_cleared":receipt["reader_grants_cleared"],"old_fact_sets_cleared":receipt["fact_sets_cleared"],
            "source_and_chunks_preserved":True,"instance_epoch_rotated":restored.instance_id != store.instance_id,
            "stale_source_acl_facts_statuses":[412,412,412],"old_audit_cursor_status":409,
            "before_reapproval":denied["reason"],"grant_alone_revives_facts":False,"after_explicit_review_value":"21天",
            "history_actions":[event["action"] for event in history],"backup_unchanged":True,
            "limits":"Operator-trusted private bundles; no encryption, automatic fencing/failover, hard RPO/RTO or semantic quality claim."}


def semantic_check(embedder):
    """Optional real-model recovery; caller supplies already authorized local weights."""
    reader = ReadIdentity("synthetic-reader",hashlib.sha256(b"synthetic-recovery-identity").hexdigest())
    with tempfile.TemporaryDirectory(prefix="rag-vector-recovery-") as temporary:
        root = Path(temporary)
        store = KnowledgeStore(root/"original.sqlite3",embedder=embedder)
        store.ingest(TEXT,"synthetic.md",IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
        def grant(target):
            target.replace_access("synthetic.md",[ReaderGrant(reader.principal_id,reader.credential_sha256)],
                condition=WriteCondition.match(target.source_access("synthetic.md")["access_etag"]))
        grant(store)
        requests = [SearchRequest(question="隔离恢复演练每21天执行一次",scope=SCOPE,retrieval=mode) for mode in ("bm25","dense","hybrid")]
        before = [store.search(request,identity=reader) for request in requests]
        assert all(result["hits"] for result in before)
        recovery.backup(store.path,root/"bundle")
        recovery.restore(root/"bundle",root/"recovered")
        restored = KnowledgeStore(root/"recovered/knowledge.sqlite3",embedder=embedder)
        assert all(not restored.search(request,identity=reader)["hits"] for request in requests)
        with store.connect() as a, restored.connect() as b:
            assert [tuple(r) for r in a.execute("SELECT * FROM chunks ORDER BY chunk_id")] == [tuple(r) for r in b.execute("SELECT * FROM chunks ORDER BY chunk_id")]
        grant(restored)
        after = [restored.search(request,identity=reader) for request in requests]
        for previous, current in zip(before,after):
            assert [{k:v for k,v in hit.items() if k != "source_etag"} for hit in previous["hits"]] == [
                {k:v for k,v in hit.items() if k != "source_etag"} for hit in current["hits"]]
        return {"embedding_identity_preserved":True,"vector_bytes_preserved":True,
            "all_three_modes_denied_until_regrant":True,"all_three_modes_same_hits_and_scores_after_regrant":True}


if __name__ == "__main__":
    print(json.dumps(demonstrate(),ensure_ascii=False,indent=2))
