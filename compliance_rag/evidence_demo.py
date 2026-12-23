"""Replay actual field citations through source-authorized SQLite and ASGI."""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile

from fastapi.testclient import TestClient

from . import facts
from .access import AccessPolicy, AccessSettings
from .api import create_app
from .conditions import WriteCondition
from .facts_demo import card_input
from .generation import RagService
from .knowledge import KnowledgeStore
from .models import IngestConfig

TEXT = (Path(__file__).resolve().parents[1]/"examples/facts/evidence-policy.md").read_text(encoding="utf-8")
CONFIG = {"standards":{"虚构山谷交接规程":{"name":"虚构山谷交接规程","code":"TRAINING-VALLEY",
    "edition":"draft-v1","synthetic":True}}}
SCOPE = {"standard_code":"TRAINING-VALLEY","edition":"draft-v1",
         "security_level":"第三级","security_class":"安全运维管理"}
ITEM = {"subject":"replay-record","property":"retention"}


def locator(citation, scope, context_chars=150):
    return {"source_name":citation["source"], "chunk_id":citation["chunk_id"],
            "source_etag":citation["source_etag"], "source_sha256":citation["source_sha256"],
            "start_char":citation["start_char"], "end_char":citation["end_char"],
            "scope":scope, "context_chars":context_chars}


def demonstrate():
    tokens = {role:secrets.token_urlsafe(32) for role in ("reader","maintainer")}
    policy = AccessPolicy(AccessSettings(principals=[{"id":role,"role":role,
        "token_sha256":hashlib.sha256(value.encode()).hexdigest()} for role,value in tokens.items()]))
    headers = {role:{"Authorization":"Bearer "+value} for role,value in tokens.items()}
    with tempfile.TemporaryDirectory(prefix="rag-evidence-replay-") as temporary:
        store = KnowledgeStore(Path(temporary)/"knowledge.sqlite3")
        for name in ("visible.md","hidden.md"):
            store.ingest(TEXT,name,IngestConfig.model_validate(CONFIG),condition=WriteCondition.create())
        app = create_app(policy)
        app.state.rag_service = RagService(store)
        with TestClient(app) as client:
            def mark(name,days):
                draft = card_input(store,name,**ITEM,quote=f"回放记录保留{days}天。",value=f"{days}天")
                current = facts.read(store,name)["fact_set_etag"]
                reply = client.post("/v1/facts/review",json={"source_name":name,"cards":[draft]},
                    headers={**headers["maintainer"],"If-Match":current})
                assert reply.status_code == 200
                return reply.json()["cards"][0]
            def grant(name):
                tag = store.source_access(name)["access_etag"]
                assert client.post("/v1/library/access/update",json={"source_name":name,"readers":["reader"]},
                    headers={**headers["maintainer"],"If-Match":tag}).status_code == 200
            def replay(reference):
                return client.post("/v1/evidence",json=reference,headers=headers["reader"])
            mark("visible.md",46)
            hidden = locator(mark("hidden.md",46),SCOPE)
            grant("visible.md")
            answer = client.post("/v1/facts/answer",json={"scope":SCOPE,"items":[ITEM]},headers=headers["reader"])
            citation = answer.json()["answers"][0]["citations"][0]
            reference = locator(citation,SCOPE,500)
            whole = client.post("/v1/library/source",json={"source_name":"visible.md"},headers=headers["reader"])
            assert whole.status_code == 403
            response = replay(reference)
            assert response.status_code == 200
            body = response.json()
            assert body["selection"]["text"] == citation["quote"]
            context = body["context"]["text"]
            assert "仅针对隔离演练" in context and "日常交接不适用该期限" in context
            assert "NETWORK-SECTION-BOUNDARY" not in context
            denied = replay(hidden)
            assert denied.status_code == 404 and "回放" not in denied.text
            old = store.source("visible.md")["source_etag"]
            store.ingest(TEXT.replace("46天","47天"),"visible.md",IngestConfig.model_validate(CONFIG),
                condition=WriteCondition.match(old))
            grant("visible.md")
            stale = replay(reference)
            assert stale.status_code == 404 and stale.json() == denied.json()
            fresh = replay(locator(mark("visible.md",47),SCOPE))
            assert fresh.status_code == 200 and fresh.json()["selection"]["text"] == "回放记录保留47天。"
            store.replace_access("visible.md",[],condition=WriteCondition.match(store.source_access("visible.md")["access_etag"]))
            revoked = replay(locator(facts.read(store,"visible.md")["cards"][0],SCOPE))
            assert revoked.status_code == 404
            return {"format":"evidence-replay-demo-v1","transport":"in-process-asgi+real-sqlite",
                "data":"ai-assisted-original-synthetic","real_llm":False,"reader_whole_source_status":403,
                "replay_status":200,"selection_matches_field_quote":True,"context_includes_qualification":True,
                "context_includes_next_security_class":False,"hidden_status":404,"stale_after_regrant_status":404,
                "fresh_version_quote":fresh.json()["selection"]["text"],"revoked_status":404}


if __name__ == "__main__":
    print(json.dumps(demonstrate(),ensure_ascii=False,indent=2))
